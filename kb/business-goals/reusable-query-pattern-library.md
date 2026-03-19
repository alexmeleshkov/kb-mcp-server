# Build Reusable Query Pattern Library to Reduce LLM Dependency

**Priority**: medium
**Owner**: [[alex-chen]]
**Status**: in-progress
**has**: [[learning-store]], [[query-intelligence]], [[natural-language-sql]], [[db-chat-nl-master]]

---

## Problem Statement

**Current Situation**:
- Every natural language query currently makes a full round-trip to the Claude API, regardless of whether an identical or semantically similar question has been asked before
- There is no mechanism to cache, reuse, or refine successful query patterns across users or sessions
- API costs scale linearly with query volume; at projected growth, this becomes a significant operating expense

**Impact**:
- Anthropic API costs projected to exceed $500/month at 5,000 queries/month
- Repeated identical questions (e.g., "show me last week's attendance") incur full LLM cost every time
- No institutional memory of what SQL patterns work well for the specific database schemas in use

---

## Business Value

**Revenue Impact**: Cost avoidance at scale
- A 40% cache-hit rate on repeat queries would reduce API spend by an estimated $200/month at 5,000 queries/month

**Cost Savings**: $200–400/month in Anthropic API costs at target query volume

**Strategic Value**:
- A growing pattern library improves query accuracy over time without additional LLM calls
- High-quality stored patterns can seed fine-tuning or few-shot examples for future model versions
- Reduces single-vendor dependency on Anthropic API availability

---

## Stakeholders

**Primary**:
- [[alex-chen]] - Technical owner; designs learning store schema and retrieval logic
- [[sara-okonkwo]] - Business sponsor; monitors cost impact and accuracy improvements

**Secondary**:
- Infrastructure team - Monitors PostgreSQL storage growth as pattern library scales
- Data team - Benefits from improved query accuracy for their own ad-hoc questions

---

## Solution Approach

The learning store persists successful (natural language question, generated SQL, schema snapshot, execution outcome) tuples. At query time, a retrieval step checks for high-similarity past queries using embedding-based search before falling back to a full Claude generation call. Retrieved patterns are injected as few-shot examples into the prompt to guide generation for near-miss cases.

---

## Required Features

**Core Features** (Must have):
- [[learning-store]] - Persists and retrieves successful query patterns, keyed by semantic embedding
- [[natural-language-sql]] - Generation pipeline that accepts injected few-shot patterns
- [[query-intelligence]] - Similarity scoring to determine whether a cached pattern is a strong match

**Nice-to-have Features**:
- [[schema-introspection]] - Schema version tagging on stored patterns to detect staleness
- [[query-validation]] - Re-validates retrieved patterns against current schema before serving

---

## Success Metrics

### Key Performance Indicators (KPIs)

1. **Cache-hit rate on repeat or similar queries**
   - Current: 0% (no caching)
   - Target: 40% cache-hit rate at 90 days post-launch
   - Measurement: Ratio of pattern-served responses to total query responses

2. **Anthropic API cost per 1,000 queries**
   - Current: ~$0.12 per 1,000 tokens, full generation on every query
   - Target: 30% reduction in cost per 1,000 queries
   - Measurement: Monthly API billing vs query volume

3. **Query accuracy improvement from patterns**
   - Current: 85% first-attempt success rate (full generation)
   - Target: 90% first-attempt success rate when patterns are available
   - Measurement: Logged query outcomes in learning store

### Success Criteria

- [ ] Learning store persists at least 500 validated patterns within 60 days of launch
- [ ] Embedding similarity search returns results in under 100ms at 10,000 stored patterns
- [ ] Cache-served patterns are validated against current schema before execution
- [ ] Pattern staleness (schema drift) is detected and flagged automatically

---

## Timeline

**Target Completion**: 2026-07-31

**Milestones**:
- 2026-03-31: Learning store schema and write path complete; patterns being stored passively
- 2026-05-15: Retrieval and similarity scoring integrated into query pipeline
- 2026-06-30: Few-shot injection from stored patterns live in production
- 2026-07-31: Cost reduction and accuracy targets measured; goal assessed

---

## Implementation

**Projects**:
- [[db-chat-nl-master]] - All components of this goal live within this project

**Features Implemented**:
- [[learning-store]]
- [[query-intelligence]]
- [[natural-language-sql]]

**Technologies Used**:
- [[postgresql]]
- [[anthropic-claude]]
- [[fastapi]]
- [[sqlalchemy]]

---

## Risks & Mitigation

**Risk 1**: Stored patterns become stale when the underlying database schema changes
- **Impact**: High
- **Probability**: Medium
- **Mitigation**: Schema snapshot is stored with each pattern; staleness check compares snapshot hash to current introspection result

**Risk 2**: Embedding model changes invalidate existing vector index
- **Impact**: Medium
- **Probability**: Low
- **Mitigation**: Embedding model version is stored with each pattern; re-indexing pipeline runs on model change

---

## Dependencies

**External Dependencies**:
- OpenAI or compatible embedding API for semantic similarity search
- PostgreSQL pgvector extension for vector storage and retrieval

**Internal Dependencies**:
- [[natural-language-data-access]] - Pattern library is only useful once the NL query pipeline has sufficient volume to populate it

---

## Progress Updates

### 2026-03-19
Learning store database schema finalised. Write path implemented — patterns are being stored passively on every successful query. Retrieval logic in design phase.

---

## Related

**Projects**: [[db-chat-nl-master]]
**Features**: [[learning-store]], [[query-intelligence]], [[natural-language-sql]], [[schema-introspection]]
**People**: [[alex-chen]], [[sara-okonkwo]]
