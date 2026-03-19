# Ipswich Chat EVAL - Context Summary

## Last Updated: 2026-01-22

## Current Status
Working on evaluation (EVAL) framework to measure accuracy of NL-to-SQL chat answers.

## Two Types of Evaluation (from conversation with Misha)
1. **EVAL A** - Data Retrieval Accuracy: Is the SQL/dataset correct?
2. **EVAL B** - Final Answer Accuracy: Is the AI's analysis/conclusion correct?

## Current Progress

### What's Done
- [x] 11 DB questions from client
- [x] Ran questions through chat, got SQL (passed/failed attempts)
- [x] Ran "passed" SQL directly in DB
- [x] Saved CSV results to Google Drive
- [x] Sent to Charlie for review

### Questions Status

**Ready for client validation (9/11):**
- Q001: How many fans went to Wrexham game in November?
- Q004: What % of American fans bought merchandise in 2025?
- Q005: What number of fans bought away ticket in 2025? And what %?
- Q006: What is average merchandise spend by country?
- Q007: How many fans went to more than 3 games in 2025?
- Q008: What is fan source of British fans by %?
- Q009: What game had highest attendance in 2025?
- Q010: What % of British fans have phone number?
- Q011: What % of American fans have email?

**Needs fixture selection (2/11):**
- Q002: Coventry "first match ever" - which match? what is "first match"?
- Q003: Oxford attendance % - which match? what is "attended"?

### Key Files
- Google Sheet: https://docs.google.com/spreadsheets/d/1n3uUknASzm3WnFYkpdNOHnPV5cMBY1ZXbOsPDuuKwZU/edit
- CSV Results: https://drive.google.com/drive/folders/1PjQWv9T3F9nTVYSLgVekkN6LBFiUrktY
- Local CSV: /Users/mac/Downloads/Ipswich Data QUESTIONS AND ANSWERS FOR EVAL DATA - Direct DB Data.csv

## Charlie's Response
> "we can just review the query to start right? Since we know the schema. To just see if it looks correct"

Charlie said:
- Two types of questions: DB questions (simple numbers) vs Analysis questions (complex)
- Start with DB questions first (easier to test)
- He can review SQL logic himself since he knows the schema

## Analysis Questions (NOT started yet - phase 2)
These require actual analysis, not just numbers:
1. Who bought tickets for X and/or Y and has/hasn't purchased tickets for Z?
2. How many members have purchased home/away tickets and what does their previous ticket purchase behaviour look like?
3. Who is applying for the ballots (how engaged, do winners purchase)?
4. How is the GA ticket sales curve of match X looking?
5. Who is a good target for hospitality marketing push (high probability of upgrading)?

## Next Steps
1. Charlie reviews SQL logic for Q001, Q004-Q011 (mark Approved/Not Approved)
2. Client clarifies fixtures for Q002, Q003
3. After approval → this becomes "ground truth"
4. Then can measure accuracy: run same questions through chat, compare with ground truth

## Key Definitions Needed from Client
- "went/attended/attendance" = ticket purchase or scan-in?
- "bought/purchased" = include refunds? comps?
- "American/British" = which country field/values?
- "have phone/email" = non-null only? validated?

## Database Connection (for direct SQL)
```
Host: fan-data-db.cbpdozebsgdg.us-east-1.rds.amazonaws.com
Database: fandata
User: dbadmin
Password: (see Heroku config vars)
```

## Related Conversation
Full context from Misha conversation about EVAL methodology is in the chat history.
Key points:
- Need "golden dataset" confirmed by client
- Two separate evals: data accuracy + answer accuracy
- Client must confirm definitions and correct answers
- Don't need Braintrust - can write simple eval function

## Technical Issues Identified (from Misha call)

### CLAUDE.md
- **Not needed** - using Claude API, not Agents SDK
- Glossary/examples in `ipswich_examples.py`, prompt in `llm.py`

### ask_clarification Tool
- **Fixed 2026-01-21**: Added workflow examples with discovery → clarification → final query
- Strengthened prompt with CRITICAL/MANDATORY language for calling tool
- Added context continuation example (remembering team from previous messages)
- Fixed country field confusion: `[fan.address_country]` vs `[fan_gdpr.country]`
- Frontend UI already implemented and working
- Deployed to Heroku

### Learning System
- Uses `learning_store.py` → RDS PostgreSQL
- Stores successful queries with usage_count
- Tracks error patterns to avoid
- Static examples in `ipswich_examples.py` (20+ including clarification workflows)

### Architecture Notes
- Using Claude API (not Agents SDK)
- Retry loop is external code (`max_iterations=15`), not in prompt
- Conversation history passed via messages array
