# Natural Language Data Access for Non-Technical Users

**Priority**: high
**Owner**: [[sara-okonkwo]]
**Status**: in-progress
**has**: [[natural-language-sql]], [[query-intelligence]], [[schema-introspection]], [[db-chat-nl-master]]

---

## Problem Statement

**Current Situation**:
- Non-technical staff (analysts, coaches, operations) must request SQL reports from the engineering team or wait for a BI dashboard to be built
- The fan database holds rich event, match, and demographic data that goes underutilised because the query interface requires SQL knowledge
- Engineering spends roughly 30% of sprint capacity on ad-hoc data requests that could be self-served

**Impact**:
- Slow turnaround on data questions (hours to days instead of seconds)
- Engineering bandwidth diverted from product work to report generation
- High-value insights remain locked behind a technical gatekeeping bottleneck

---

## Business Value

**Revenue Impact**: Indirect — faster insight cycle supports better match-day and commercial decisions
- Quicker access to fan engagement data enables timely campaign targeting

**Cost Savings**: Estimated 30% reduction in ad-hoc engineering data-request time
- Equivalent to roughly 0.3 FTE redirected to product work per quarter

**Strategic Value**:
- Positions the platform as a self-serve analytics tool, increasing stickiness for non-technical stakeholders
- Provides a foundation for expanding natural language query capabilities to partner clubs

---

## Stakeholders

**Primary**:
- [[sara-okonkwo]] - Product owner; defines acceptance criteria and user research
- [[alex-chen]] - Technical lead; owns Claude integration and SQL generation pipeline

**Secondary**:
- Operations team - Primary end users of the natural language interface
- Data team - Consumers of query history and learning store outputs

---

## Solution Approach

Use Claude to translate plain-English questions into validated SQL, execute against the correct backend (PostgreSQL, Azure SQL, or DuckDB), stream results back over SSE, and surface them in the chat interface with optional visualizations. A learning store accumulates successful query patterns to improve accuracy over time.

---

## Required Features

**Core Features** (Must have):
- [[natural-language-sql]] - Translates user questions to verified SQL via Claude
- [[schema-introspection]] - Provides Claude with accurate, up-to-date schema context
- [[query-validation]] - Rejects or corrects unsafe or invalid generated SQL before execution
- [[sse-streaming]] - Streams query results incrementally so users see progress

**Nice-to-have Features**:
- [[query-intelligence]] - Suggests query refinements and detects ambiguous intent
- [[learning-store]] - Retains successful patterns to reduce LLM calls over time
- [[data-visualization]] - Renders tabular results as charts where appropriate

---

## Success Metrics

### Key Performance Indicators (KPIs)

1. **Self-serve query rate**
   - Current: ~10% of data questions answered without engineering involvement
   - Target: 70% self-served within 6 months of launch
   - Measurement: Ratio of chat queries to engineering data-request tickets

2. **Query success rate**
   - Current: N/A (feature not live)
   - Target: 85% of submitted questions return a valid result on first attempt
   - Measurement: Logged query outcomes in the learning store

3. **Engineering ad-hoc request volume**
   - Current: ~12 requests per sprint
   - Target: Under 4 per sprint
   - Measurement: Ticket tracking

### Success Criteria

- [ ] Non-technical user can ask a plain-English question and receive a result without any SQL knowledge
- [ ] Query validation prevents any destructive or malformed SQL from reaching the database
- [ ] Result streaming begins within 3 seconds of query submission
- [ ] Learning store improves repeat-query accuracy by at least 20% within 60 days

---

## Timeline

**Target Completion**: 2026-06-30

**Milestones**:
- 2026-01-15: Schema introspection and prompt context pipeline complete
- 2026-02-28: MVP natural language SQL with basic validation live in staging
- 2026-04-30: Learning store integrated; streaming stable in production
- 2026-06-30: Self-serve query rate target reached; goal marked complete

---

## Implementation

**Projects**:
- [[db-chat-nl-master]] - Primary delivery vehicle for all features under this goal

**Features Implemented**:
- [[natural-language-sql]]
- [[schema-introspection]]
- [[query-validation]]
- [[sse-streaming]]
- [[learning-store]]

**Technologies Used**:
- [[anthropic-claude]]
- [[fastapi]]
- [[postgresql]]
- [[azure-sql]]
- [[duckdb]]
- [[sse]]

---

## Risks & Mitigation

**Risk 1**: Claude generates plausible but semantically incorrect SQL for complex joins
- **Impact**: High
- **Probability**: Medium
- **Mitigation**: Query validation layer rejects structurally invalid SQL; learning store flags low-confidence patterns for human review

**Risk 2**: Schema changes break existing natural language query patterns
- **Impact**: Medium
- **Probability**: Medium
- **Mitigation**: Schema introspection runs at query time; learning store patterns are versioned against schema snapshots

---

## Dependencies

**External Dependencies**:
- Anthropic Claude API uptime and rate limits
- Database schema stability across Azure SQL and PostgreSQL environments

**Internal Dependencies**:
- [[streamline-saas-onboarding]] - Shared Stripe/auth infrastructure must be stable before scaling user access

---

## Progress Updates

### 2026-02-28
MVP natural language SQL feature deployed to staging. Query validation catching ~15% of generated queries before execution. Schema introspection latency acceptable at under 200ms.

### 2026-03-19
Learning store schema finalised. SSE streaming tested under concurrent load. On track for April production deployment.

---

## Related

**Projects**: [[db-chat-nl-master]]
**Features**: [[natural-language-sql]], [[query-intelligence]], [[schema-introspection]], [[learning-store]], [[sse-streaming]]
**People**: [[sara-okonkwo]], [[alex-chen]], [[priya-nair]]
