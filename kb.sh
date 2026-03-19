#!/bin/bash
# kb.sh — KB local stack manager
#
# Usage:
#   ./kb.sh start          Start all services
#   ./kb.sh stop           Stop all services
#   ./kb.sh restart        Restart all services
#   ./kb.sh status         Show status of all services
#   ./kb.sh setup          First-time setup (install Python deps)
#   ./kb.sh import         Run KB import into FalkorDB
#   ./kb.sh import --drop  Re-import from scratch (clears existing graph)
#   ./kb.sh logs [service] Show logs (falkordb | mcp | all)

set -uo pipefail

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$SCRIPT_DIR/.mcp-server.pid"
LOG_DIR="$SCRIPT_DIR/logs"
MCP_LOG="$LOG_DIR/mcp-server.log"

FALKORDB_CONTAINER="falkordb"
FALKORDB_BROWSER_CONTAINER="falkordb-browser"

FALKORDB_PORT=6379
BROWSER_PORT=3000
MCP_PORT=9000

# ---------------------------------------------------------------------------
# Colors
# ---------------------------------------------------------------------------
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
DIM='\033[2m'
NC='\033[0m'

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
line()    { echo -e "${DIM}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"; }
ok()      { echo -e "  ${GREEN}✓${NC} $1"; }
fail()    { echo -e "  ${RED}✗${NC} $1"; }
warn()    { echo -e "  ${YELLOW}!${NC} $1"; }
info()    { echo -e "  ${BLUE}→${NC} $1"; }
step()    { echo -e "\n${CYAN}${BOLD}▸ $1${NC}"; }
header()  {
    echo ""
    line
    echo -e "  ${BOLD}$1${NC}"
    line
}

# Check if a docker container is running
container_running() {
    docker ps --filter "name=^${1}$" --filter "status=running" --format "{{.Names}}" 2>/dev/null | grep -q "^${1}$"
}

# Check if a docker container exists (running or stopped)
container_exists() {
    docker ps -a --filter "name=^${1}$" --format "{{.Names}}" 2>/dev/null | grep -q "^${1}$"
}

# Check if MCP server process is alive
mcp_running() {
    if [[ ! -f "$PID_FILE" ]]; then return 1; fi
    local pid
    pid=$(cat "$PID_FILE")
    ps -p "$pid" > /dev/null 2>&1
}

# Start a container: create it if it doesn't exist, start it if stopped
start_container() {
    local name=$1
    local run_cmd=$2

    if container_running "$name"; then
        ok "$name already running"
        return 0
    fi

    if container_exists "$name"; then
        info "Starting existing $name container..."
        docker start "$name" > /dev/null
    else
        info "Creating $name container..."
        eval "$run_cmd" > /dev/null
    fi

    # Wait up to 8s
    local i=0
    while ! container_running "$name" && [[ $i -lt 8 ]]; do
        sleep 1; ((i++))
    done

    if container_running "$name"; then
        ok "$name started"
    else
        fail "$name failed to start — run: docker logs $name"
        return 1
    fi
}

# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

cmd_status() {
    header "KB Stack Status"

    # FalkorDB
    if container_running "$FALKORDB_CONTAINER"; then
        echo -e "  ${GREEN}●${NC} FalkorDB          running  ${DIM}(port $FALKORDB_PORT)${NC}"
    else
        echo -e "  ${RED}●${NC} FalkorDB          stopped"
    fi

    # FalkorDB Browser
    if container_running "$FALKORDB_BROWSER_CONTAINER"; then
        echo -e "  ${GREEN}●${NC} FalkorDB Browser  running  ${DIM}(http://localhost:$BROWSER_PORT)${NC}"
    else
        echo -e "  ${RED}●${NC} FalkorDB Browser  stopped"
    fi

    # MCP Server
    if mcp_running; then
        local pid
        pid=$(cat "$PID_FILE")
        echo -e "  ${GREEN}●${NC} MCP Server        running  ${DIM}(port $MCP_PORT, pid $pid)${NC}"
    else
        echo -e "  ${RED}●${NC} MCP Server        stopped"
    fi

    line
    echo ""
}

cmd_start() {
    header "Starting KB Stack"

    mkdir -p "$LOG_DIR"

    # FalkorDB
    step "FalkorDB (graph database)"
    start_container "$FALKORDB_CONTAINER" \
        "docker run -d --name $FALKORDB_CONTAINER -p $FALKORDB_PORT:6379 -v falkordb_data:/data --restart unless-stopped falkordb/falkordb:latest"

    # FalkorDB Browser
    step "FalkorDB Browser"
    start_container "$FALKORDB_BROWSER_CONTAINER" \
        "docker run -d --name $FALKORDB_BROWSER_CONTAINER -p $BROWSER_PORT:3000 -e FALKORDB_URL=redis://localhost:$FALKORDB_PORT --restart unless-stopped falkordb/falkordb-browser:latest"

    # MCP Server
    step "MCP Server (Python)"
    if mcp_running; then
        ok "MCP server already running (pid $(cat "$PID_FILE"))"
    else
        cd "$SCRIPT_DIR"
        python -m server.main >> "$MCP_LOG" 2>&1 &
        echo $! > "$PID_FILE"
        sleep 2

        if mcp_running; then
            ok "MCP server started (pid $(cat "$PID_FILE")) — logs: $MCP_LOG"
        else
            fail "MCP server failed to start — check: ./kb.sh logs mcp"
        fi
    fi

    echo ""
    cmd_status
}

cmd_stop() {
    header "Stopping KB Stack"

    # MCP Server
    step "MCP Server"
    if mcp_running; then
        local pid
        pid=$(cat "$PID_FILE")
        kill "$pid" 2>/dev/null && ok "MCP server stopped (pid $pid)" || fail "Could not stop MCP server"
        rm -f "$PID_FILE"
    else
        warn "MCP server was not running"
    fi

    # Docker containers
    for name in "$FALKORDB_BROWSER_CONTAINER" "$FALKORDB_CONTAINER"; do
        step "$name"
        if container_running "$name"; then
            docker stop "$name" > /dev/null && ok "$name stopped" || fail "Could not stop $name"
        else
            warn "$name was not running"
        fi
    done

    echo ""
}

cmd_restart() {
    cmd_stop
    sleep 1
    cmd_start
}

cmd_setup() {
    header "First-Time Setup"

    # Python deps
    step "Python dependencies"
    if python -c "import falkordb, mcp, redis, dotenv, yaml, openai" 2>/dev/null; then
        ok "Dependencies already installed"
    elif cd "$SCRIPT_DIR" && pip install -r requirements.txt -q; then
        ok "Dependencies installed"
    else
        fail "pip install failed"
        return 1
    fi

    echo ""
    ok "Setup complete — run ${BOLD}./kb.sh start${NC} to start the stack"
    echo ""
}

cmd_import() {
    header "KB Import"

    local drop_flag=""
    if [[ "${1:-}" == "--drop" ]]; then
        drop_flag="--drop"
        warn "Running with --drop: existing graph will be cleared"
        echo ""
    fi

    # Check FalkorDB is running
    if ! container_running "$FALKORDB_CONTAINER"; then
        fail "FalkorDB is not running — run: ./kb.sh start"
        return 1
    fi

    # Check OpenAI API key
    if [[ -z "${OPENAI_API_KEY:-}" ]]; then
        warn "OPENAI_API_KEY not set — embeddings will be skipped (semantic search disabled)"
        echo ""
    fi

    cd "$SCRIPT_DIR"
    # shellcheck disable=SC2086
    python -m import.run_import $drop_flag

    local exit_code=$?
    echo ""
    if [[ $exit_code -eq 0 ]]; then
        ok "Import finished"
        if mcp_running; then
            warn "MCP server is running — restart it to pick up new data: ${BOLD}./kb.sh restart${NC}"
        fi
    else
        fail "Import failed (exit code $exit_code)"
    fi
    echo ""
}

cmd_logs() {
    local service="${1:-all}"

    case "$service" in
        falkordb)
            step "FalkorDB logs"
            docker logs --tail 50 -f "$FALKORDB_CONTAINER"
            ;;
        mcp)
            step "MCP Server logs ($MCP_LOG)"
            if [[ -f "$MCP_LOG" ]]; then
                tail -f "$MCP_LOG"
            else
                warn "No MCP log found — server may not have been started yet"
            fi
            ;;
        all)
            step "MCP Server logs (last 30 lines)"
            if [[ -f "$MCP_LOG" ]]; then
                tail -30 "$MCP_LOG"
            else
                warn "No MCP log found"
            fi
            echo ""
            step "FalkorDB logs (last 15 lines)"
            docker logs --tail 15 "$FALKORDB_CONTAINER" 2>&1
            ;;
        *)
            fail "Unknown service: $service"
            info "Available: falkordb | mcp | all"
            ;;
    esac
}

cmd_help() {
    echo ""
    echo -e "${BOLD}KB Stack Manager${NC}"
    line
    echo -e "  ${CYAN}./kb.sh start${NC}            Start all services"
    echo -e "  ${CYAN}./kb.sh stop${NC}             Stop all services"
    echo -e "  ${CYAN}./kb.sh restart${NC}          Restart all services"
    echo -e "  ${CYAN}./kb.sh status${NC}           Show service status"
    echo -e "  ${CYAN}./kb.sh setup${NC}            First-time setup (install Python deps)"
    echo -e "  ${CYAN}./kb.sh import${NC}           Import KB into FalkorDB (incremental)"
    echo -e "  ${CYAN}./kb.sh import --drop${NC}    Re-import from scratch (clears graph)"
    echo -e "  ${CYAN}./kb.sh logs [service]${NC}   Tail logs (falkordb | mcp | all)"
    line
    echo ""
}

# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
case "${1:-help}" in
    start)   cmd_start ;;
    stop)    cmd_stop ;;
    restart) cmd_restart ;;
    status)  cmd_status ;;
    setup)   cmd_setup ;;
    import)  cmd_import "${2:-}" ;;
    logs)    cmd_logs "${2:-all}" ;;
    help|--help|-h) cmd_help ;;
    *)
        fail "Unknown command: $1"
        cmd_help
        exit 1
        ;;
esac
