"""
Pre-loaded few-shot examples for Ipswich Town FC fan data queries.

These examples help the LLM understand:
- Domain terminology (ballots, GA tickets, hospitality, etc.)
- Common query patterns for fan data
- Table relationships and naming conventions

IMPORTANT: This database is Azure SQL. Use T-SQL syntax:
- Column names use [brackets] like [access.fan_id]
- Use TOP N instead of LIMIT N
- Use GETDATE() for current date
- Use YEAR(), MONTH() for date parts
"""

# Domain glossary for Ipswich
IPSWICH_GLOSSARY = """
## Ipswich Town FC Domain Terms

- **GA tickets** = General Admission tickets (regular match tickets)
- **Hospitality** = Premium/VIP tickets with enhanced experience
- **Ballot** = Ticket allocation lottery system for high-demand matches
- **Home tickets** = Tickets for matches at Portman Road ([ticket.product_location] = 'Home')
- **Away tickets** = Tickets for away matches ([ticket.product_location] = 'Away')
- **Fan source** = How the fan first connected with the club (fan_source table)
- **Attended/Scanned** = Fan entered the stadium ([access.entry_datetime] IS NOT NULL)
- **Activity scale** = Fan engagement level in fan_gdpr table

## Key Table Relationships

- `fan` table: [fan.id] is the primary fan identifier, [fan.address_country] = actual country name
- `ticket` table: [ticket.fan_id_beneficiary] = who uses the ticket, [ticket.fan_id_purchaser] = who bought it
- `access` table: [access.fan_id] = who attended, [access.entry_datetime] = when they entered
- `fan_gdpr` table: [fan_gdpr.fan_id] links to fan, [fan_gdpr.country] = REGION category (not country!)
- Match info: [access.product_opponent_name] or [ticket.product_opponent_name]
- Match date: [access.product_start_datetime] or [ticket.product_start_datetime]

## IMPORTANT: Two Different "Country" Fields

1. **[fan.address_country]** = ACTUAL COUNTRY NAMES (use this for "by country" questions!)
   - Values: 'United Kingdom', 'United States', 'Nigeria', 'Germany', etc.
   - Use for: "fans by country", "American fans", "British fans", "how many from USA"

2. **[fan_gdpr.country]** = REGION CATEGORIES only (EU vs Non-EU)
   - Values: 'EU', 'Non EU', 'Unknown', NULL
   - Use for: "EU fans", "Non-EU fans", GDPR-related queries
"""

# Pre-loaded few-shot examples with Azure SQL (T-SQL) syntax
IPSWICH_FEW_SHOT_EXAMPLES = [
    # ===== CLARIFICATION EXAMPLES - CRITICAL: MUST call ask_clarification when multiple results =====
    {
        "question": "How many fans went to the Coventry game?",
        "workflow": """STEP 1: Run discovery query to find all Coventry games
STEP 2: If 2+ games found -> MUST call ask_clarification tool (DO NOT just show table!)
STEP 3: Wait for user to select, then run attendance query for that specific game""",
        "discovery_sql": """SELECT DISTINCT [access.product_opponent_name], CAST([access.product_start_datetime] AS DATE) as game_date, [access.product_location]
FROM access
WHERE [access.product_opponent_name] LIKE '%Coventry%'
ORDER BY game_date DESC""",
        "action_if_multiple": "CALL ask_clarification with question='Which Coventry game do you mean?' and options from query results",
        "final_sql_after_clarification": """SELECT COUNT(DISTINCT [access.fan_id]) as attendance
FROM access
WHERE [access.product_opponent_name] LIKE '%Coventry%'
AND CAST([access.product_start_datetime] AS DATE) = '2024-12-06'
AND [access.entry_datetime] IS NOT NULL""",
        "category": "clarification_required"
    },
    {
        "question": "What was the attendance for the Blackburn game yesterday?",
        "workflow": """STEP 1: Run discovery query - 'yesterday' is ambiguous, check what Blackburn games exist
STEP 2: If 2+ games found -> MUST call ask_clarification (even if user said 'yesterday')
STEP 3: After user selects specific date, run attendance count""",
        "discovery_sql": """SELECT DISTINCT [access.product_opponent_name], CAST([access.product_start_datetime] AS DATE) as game_date, [access.product_location]
FROM access
WHERE [access.product_opponent_name] LIKE '%Blackburn%'
ORDER BY game_date DESC""",
        "action_if_multiple": "CALL ask_clarification: 'Which Blackburn game? I found multiple:' with dates as options",
        "category": "clarification_required"
    },
    {
        "question": "How many fans went to the one on 2026-01-17",
        "context_note": "If this follows a previous question about a specific team (e.g., Blackburn), REMEMBER that context!",
        "sql": """-- User is referring to previous context (e.g., Blackburn game)
-- Use the team name from previous conversation + the specific date
SELECT COUNT(DISTINCT [access.fan_id]) as attendance
FROM access
WHERE [access.product_opponent_name] LIKE '%Blackburn%'  -- from previous context
AND CAST([access.product_start_datetime] AS DATE) = '2026-01-17'
AND [access.entry_datetime] IS NOT NULL""",
        "category": "context_continuation"
    },

    # ===== TICKET PURCHASE PATTERNS =====
    {
        "question": "Who bought tickets for the Manchester United game but hasn't purchased tickets for the Liverpool game?",
        "sql": """
SELECT DISTINCT f.[fan.id], f.[fan.first_name], f.[fan.last_name], f.[fan.email]
FROM fan f
JOIN ticket t1 ON f.[fan.id] = t1.[ticket.fan_id_beneficiary]
WHERE t1.[ticket.product_opponent_name] LIKE '%Manchester United%'
AND f.[fan.id] NOT IN (
    SELECT DISTINCT [ticket.fan_id_beneficiary]
    FROM ticket
    WHERE [ticket.product_opponent_name] LIKE '%Liverpool%'
)
""",
        "category": "ticket_segmentation"
    },
    {
        "question": "How many fans bought away tickets this season?",
        "sql": """
SELECT COUNT(DISTINCT [ticket.fan_id_beneficiary]) as away_ticket_buyers
FROM ticket
WHERE [ticket.product_location] = 'Away'
AND YEAR([ticket.transaction_datetime]) = YEAR(GETDATE())
""",
        "category": "away_tickets"
    },

    # ===== ATTENDANCE ANALYSIS =====
    {
        "question": "How many fans went to the Wrexham game in November?",
        "sql": """
SELECT COUNT(DISTINCT [access.fan_id]) as attendees
FROM access
WHERE [access.product_opponent_name] LIKE '%Wrexham%'
AND MONTH([access.product_start_datetime]) = 11
AND [access.entry_datetime] IS NOT NULL
""",
        "category": "attendance"
    },
    {
        "question": "How many fans went to their first Ipswich match ever at the Coventry game in December?",
        "sql": """
WITH first_match AS (
    SELECT [access.fan_id], MIN([access.product_start_datetime]) as first_event
    FROM access
    WHERE [access.entry_datetime] IS NOT NULL
    GROUP BY [access.fan_id]
)
SELECT COUNT(DISTINCT a.[access.fan_id]) as first_timers
FROM access a
JOIN first_match fm ON a.[access.fan_id] = fm.[access.fan_id]
WHERE a.[access.product_opponent_name] LIKE '%Coventry%'
AND MONTH(a.[access.product_start_datetime]) = 12
AND a.[access.entry_datetime] IS NOT NULL
AND a.[access.product_start_datetime] = fm.first_event
""",
        "category": "first_timers"
    },
    {
        "question": "What percentage of people who bought tickets for the Oxford United game attended?",
        "sql": """
WITH ticket_buyers AS (
    SELECT DISTINCT [ticket.fan_id_beneficiary] as fan_id
    FROM ticket
    WHERE [ticket.product_opponent_name] LIKE '%Oxford%'
),
attendees AS (
    SELECT DISTINCT [access.fan_id] as fan_id
    FROM access
    WHERE [access.product_opponent_name] LIKE '%Oxford%'
    AND [access.entry_datetime] IS NOT NULL
)
SELECT
    COUNT(DISTINCT tb.fan_id) as total_buyers,
    COUNT(DISTINCT a.fan_id) as attended,
    CAST(COUNT(DISTINCT a.fan_id) AS FLOAT) / NULLIF(COUNT(DISTINCT tb.fan_id), 0) * 100 as attendance_rate
FROM ticket_buyers tb
LEFT JOIN attendees a ON tb.fan_id = a.fan_id
""",
        "category": "conversion"
    },
    {
        "question": "What game had the highest attendance in 2025?",
        "sql": """
SELECT TOP 1
    [access.product_opponent_name] as opponent,
    CAST([access.product_start_datetime] AS DATE) as game_date,
    COUNT(DISTINCT [access.fan_id]) as attendance
FROM access
WHERE YEAR([access.product_start_datetime]) = 2025
AND [access.entry_datetime] IS NOT NULL
GROUP BY [access.product_opponent_name], CAST([access.product_start_datetime] AS DATE)
ORDER BY attendance DESC
""",
        "category": "attendance"
    },
    {
        "question": "How many fans went to more than 3 games in 2025?",
        "sql": """
SELECT COUNT(*) as loyal_fans
FROM (
    SELECT [access.fan_id], COUNT(DISTINCT CAST([access.product_start_datetime] AS DATE)) as games_attended
    FROM access
    WHERE YEAR([access.product_start_datetime]) = 2025
    AND [access.entry_datetime] IS NOT NULL
    GROUP BY [access.fan_id]
    HAVING COUNT(DISTINCT CAST([access.product_start_datetime] AS DATE)) > 3
) t
""",
        "category": "loyalty"
    },

    # ===== MERCHANDISE =====
    {
        "question": "What percentage of Non-EU fans bought merchandise in 2025?",
        "sql": """
WITH non_eu_fans AS (
    SELECT [fan_gdpr.fan_id] as fan_id
    FROM fan_gdpr
    WHERE [fan_gdpr.country] = 'Non EU'
),
merch_buyers AS (
    SELECT DISTINCT [merchandise_sale.fan_id] as fan_id
    FROM merchandise_sale
    WHERE YEAR([merchandise_sale.order_datetime]) = 2025
)
SELECT
    COUNT(DISTINCT nef.fan_id) as total_non_eu_fans,
    COUNT(DISTINCT mb.fan_id) as bought_merch,
    CAST(COUNT(DISTINCT mb.fan_id) AS FLOAT) / NULLIF(COUNT(DISTINCT nef.fan_id), 0) * 100 as percentage
FROM non_eu_fans nef
LEFT JOIN merch_buyers mb ON nef.fan_id = mb.fan_id
""",
        "category": "merchandise"
    },
    {
        "question": "What is the average merchandise spend of fans by country?",
        "sql": """
SELECT TOP 20
    f.[fan.address_country] as country,
    COUNT(DISTINCT m.[merchandise_sale.fan_id]) as buyers,
    AVG(m.[merchandise_sale.total_price]) as avg_spend,
    SUM(m.[merchandise_sale.total_price]) as total_spend
FROM fan f
JOIN merchandise_sale m ON f.[fan.id] = m.[merchandise_sale.fan_id]
WHERE f.[fan.address_country] IS NOT NULL
GROUP BY f.[fan.address_country]
ORDER BY total_spend DESC
""",
        "category": "merchandise"
    },
    {
        "question": "How many fans in each country bought merchandise in 2025?",
        "sql": """
SELECT TOP 20
    f.[fan.address_country] as country,
    COUNT(DISTINCT m.[merchandise_sale.fan_id]) as fans_who_bought
FROM fan f
JOIN merchandise_sale m ON f.[fan.id] = m.[merchandise_sale.fan_id]
WHERE YEAR(m.[merchandise_sale.order_datetime]) = 2025
AND f.[fan.address_country] IS NOT NULL
GROUP BY f.[fan.address_country]
ORDER BY fans_who_bought DESC
""",
        "category": "merchandise"
    },

    # ===== FAN SOURCE & DEMOGRAPHICS =====
    {
        "question": "What is the fan source of all EU fans by percentage?",
        "sql": """
WITH eu_fans AS (
    SELECT [fan_gdpr.fan_id] as fan_id
    FROM fan_gdpr
    WHERE [fan_gdpr.country] = 'EU'
),
total_eu AS (
    SELECT COUNT(*) as cnt FROM eu_fans
)
SELECT
    fs.[fan_source.source_name] as source_name,
    COUNT(DISTINCT fs.[fan_source.fan_id]) as count,
    CAST(COUNT(DISTINCT fs.[fan_source.fan_id]) AS FLOAT) /
        (SELECT cnt FROM total_eu) * 100 as percentage
FROM fan_source fs
JOIN eu_fans ef ON fs.[fan_source.fan_id] = ef.fan_id
GROUP BY fs.[fan_source.source_name]
ORDER BY count DESC
""",
        "category": "demographics"
    },
    {
        "question": "What percentage of EU fans do we have a phone number for?",
        "sql": """
SELECT
    COUNT(DISTINCT g.[fan_gdpr.fan_id]) as total_eu,
    COUNT(DISTINCT CASE WHEN f.[fan.mobile] IS NOT NULL AND f.[fan.mobile] != '' THEN f.[fan.id] END) as has_phone,
    CAST(COUNT(DISTINCT CASE WHEN f.[fan.mobile] IS NOT NULL AND f.[fan.mobile] != '' THEN f.[fan.id] END) AS FLOAT) /
        NULLIF(COUNT(DISTINCT g.[fan_gdpr.fan_id]), 0) * 100 as percentage
FROM fan_gdpr g
JOIN fan f ON g.[fan_gdpr.fan_id] = f.[fan.id]
WHERE g.[fan_gdpr.country] = 'EU'
""",
        "category": "data_quality"
    },
    {
        "question": "What percentage of Non-EU fans do we have an email for?",
        "sql": """
SELECT
    COUNT(DISTINCT g.[fan_gdpr.fan_id]) as total_non_eu,
    COUNT(DISTINCT CASE WHEN f.[fan.email] IS NOT NULL AND f.[fan.email] != '' THEN f.[fan.id] END) as has_email,
    CAST(COUNT(DISTINCT CASE WHEN f.[fan.email] IS NOT NULL AND f.[fan.email] != '' THEN f.[fan.id] END) AS FLOAT) /
        NULLIF(COUNT(DISTINCT g.[fan_gdpr.fan_id]), 0) * 100 as percentage
FROM fan_gdpr g
JOIN fan f ON g.[fan_gdpr.fan_id] = f.[fan.id]
WHERE g.[fan_gdpr.country] = 'Non EU'
""",
        "category": "data_quality"
    },
    {
        "question": "How many fans are there by region?",
        "sql": """
SELECT
    COALESCE([fan_gdpr.country], 'No Data') as region,
    COUNT(*) as fan_count
FROM fan_gdpr
GROUP BY [fan_gdpr.country]
ORDER BY fan_count DESC
""",
        "category": "demographics"
    },

    # ===== HOSPITALITY TARGETING =====
    {
        "question": "Who is a good target for hospitality marketing? Find fans who attend regularly but haven't bought hospitality yet.",
        "sql": """
WITH regular_attenders AS (
    SELECT [access.fan_id] as fan_id, COUNT(DISTINCT CAST([access.product_start_datetime] AS DATE)) as games_attended
    FROM access
    WHERE [access.entry_datetime] IS NOT NULL
    AND YEAR([access.product_start_datetime]) = YEAR(GETDATE())
    GROUP BY [access.fan_id]
    HAVING COUNT(DISTINCT CAST([access.product_start_datetime] AS DATE)) >= 3
),
hospitality_buyers AS (
    SELECT DISTINCT [ticket.fan_id_beneficiary] as fan_id
    FROM ticket
    WHERE [ticket.product_description] LIKE '%Hospitality%'
    OR [ticket.product_description] LIKE '%VIP%'
    OR [ticket.product_description] LIKE '%Premium%'
)
SELECT TOP 100 f.[fan.id], f.[fan.first_name], f.[fan.last_name], f.[fan.email], ra.games_attended
FROM fan f
JOIN regular_attenders ra ON f.[fan.id] = ra.fan_id
WHERE f.[fan.id] NOT IN (SELECT fan_id FROM hospitality_buyers)
ORDER BY ra.games_attended DESC
""",
        "category": "marketing"
    },

    # ===== TICKET SALES ANALYSIS =====
    {
        "question": "How is the GA ticket sales curve for the Chelsea match looking?",
        "sql": """
SELECT
    CAST([ticket.transaction_datetime] AS DATE) as purchase_date,
    COUNT(*) as tickets_sold,
    SUM(COUNT(*)) OVER (ORDER BY CAST([ticket.transaction_datetime] AS DATE)) as cumulative_sales
FROM ticket
WHERE [ticket.product_opponent_name] LIKE '%Chelsea%'
AND [ticket.product_location] = 'Home'
GROUP BY CAST([ticket.transaction_datetime] AS DATE)
ORDER BY purchase_date
""",
        "category": "sales_curve"
    },

    # ===== MEMBER BEHAVIOR =====
    {
        "question": "How many members have purchased home tickets and what does their previous ticket purchase behaviour look like this season?",
        "sql": """
WITH members AS (
    SELECT DISTINCT [membership.fan_id] as fan_id
    FROM membership
    WHERE [membership.status] = 'Active'
),
member_tickets AS (
    SELECT
        m.fan_id,
        COUNT(DISTINCT CASE WHEN t.[ticket.product_location] = 'Home' THEN t.[ticket.id] END) as home_tickets,
        COUNT(DISTINCT CASE WHEN t.[ticket.product_location] = 'Away' THEN t.[ticket.id] END) as away_tickets,
        COUNT(DISTINCT t.[ticket.id]) as total_tickets
    FROM members m
    LEFT JOIN ticket t ON m.fan_id = t.[ticket.fan_id_beneficiary]
        AND YEAR(t.[ticket.transaction_datetime]) = YEAR(GETDATE())
    GROUP BY m.fan_id
)
SELECT
    COUNT(DISTINCT CASE WHEN home_tickets > 0 THEN fan_id END) as members_with_home_tickets,
    AVG(CAST(home_tickets AS FLOAT)) as avg_home_tickets,
    AVG(CAST(away_tickets AS FLOAT)) as avg_away_tickets,
    AVG(CAST(total_tickets AS FLOAT)) as avg_total_tickets
FROM member_tickets
""",
        "category": "membership"
    }
]


def get_ipswich_examples() -> list[dict]:
    """Return all Ipswich few-shot examples."""
    return IPSWICH_FEW_SHOT_EXAMPLES


def get_ipswich_glossary() -> str:
    """Return domain glossary for Ipswich."""
    return IPSWICH_GLOSSARY
