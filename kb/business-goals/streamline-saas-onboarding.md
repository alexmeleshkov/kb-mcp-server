# Streamline SaaS Onboarding and Improve Sign-Up Conversion

**Priority**: critical
**Owner**: [[sara-okonkwo]]
**Status**: in-progress
**has**: [[user-registration]], [[onboarding-flow]], [[stripe-user-signup]], [[subscription-purchase]], [[plan-selection]], [[ac-module]]

---

## Problem Statement

**Current Situation**:
- The sign-up flow spans multiple disconnected pages with no consistent progress indication
- Users can enter the funnel via three different paths (standard, invite-based, Stripe-linked) and the experience diverges significantly between them
- Drop-off is highest at the plan selection and payment steps

**Impact**:
- Estimated 40% of users who begin registration do not complete subscription purchase
- Support receives approximately 15 tickets per week related to confusing onboarding steps
- Lost revenue from incomplete sign-ups represents the largest single growth lever

---

## Business Value

**Revenue Impact**: Direct — every percentage point improvement in conversion increases MRR
- Recovering 10% of drop-off at the payment step is estimated at $8,000 additional MRR

**Cost Savings**: Reduction in support ticket volume
- Target: 50% fewer onboarding-related support contacts within 3 months of launch

**Strategic Value**:
- A polished onboarding experience differentiates the product in a competitive SaaS market
- Invite-based and Stripe-linked flows unlock partnership and reseller distribution channels

---

## Stakeholders

**Primary**:
- [[sara-okonkwo]] - Product owner; owns funnel metrics and user research
- [[jordan-riley]] - Technical lead; owns all sign-up flow and Stripe integration code

**Secondary**:
- Growth team - Monitors conversion funnel and runs A/B experiments
- Customer success - Receives reduced support burden when onboarding is clearer

---

## Solution Approach

Unify all three sign-up paths (standard, invite, Stripe-linked) under a single stepper-navigation shell that gives users a clear sense of progress. Each step is an independent MobX-backed form slice. Stripe Elements handles payment collection. The flow is deployed as a Module Federation remote so the host shell application loads it independently without full re-deploy cycles.

---

## Required Features

**Core Features** (Must have):
- [[user-registration]] - Standard email/password sign-up with reCAPTCHA protection
- [[invite-based-signup]] - Token-validated flow for invited users, pre-fills team context
- [[stripe-user-signup]] - Stripe-linked path that ties identity to an existing Stripe customer
- [[plan-selection]] - Presents available subscription tiers with clear feature differentiation
- [[subscription-purchase]] - Stripe Elements payment form with error recovery
- [[stepper-navigation]] - Shared progress indicator component used across all flow variants
- [[onboarding-flow]] - Post-sign-up wizard that activates the account and configures defaults

**Nice-to-have Features**:
- [[analytics-tracking]] - Funnel event tracking to measure per-step drop-off
- [[password-reset]] - Reduces support load for locked-out users mid-funnel

---

## Success Metrics

### Key Performance Indicators (KPIs)

1. **Sign-up to subscription conversion rate**
   - Current: ~60% (40% drop-off)
   - Target: 78% conversion within 90 days of launch
   - Measurement: Stripe subscription created events vs registration started events

2. **Onboarding completion rate**
   - Current: 55% of new subscribers complete the onboarding wizard
   - Target: 80% completion rate
   - Measurement: Onboarding completion event logged in analytics

3. **Support tickets related to onboarding**
   - Current: ~15 per week
   - Target: Under 7 per week
   - Measurement: Support ticket tagging

### Success Criteria

- [ ] All three sign-up paths share the stepper-navigation shell with consistent UX
- [ ] Stripe payment errors are surfaced inline with actionable messages, not generic failures
- [ ] Onboarding wizard completes account activation without requiring engineering intervention
- [ ] Module Federation remote deploys independently without requiring host shell re-deploy
- [ ] reCAPTCHA blocks bot registrations without adding friction for real users

---

## Timeline

**Target Completion**: 2026-05-31

**Milestones**:
- 2026-02-01: Stepper navigation shell and MobX store architecture agreed
- 2026-03-15: Standard and invite sign-up flows live in staging
- 2026-04-15: Stripe-linked flow and subscription purchase live in staging
- 2026-05-01: Full funnel live in production with analytics tracking
- 2026-05-31: Conversion target validated; goal marked complete

---

## Implementation

**Projects**:
- [[ac-module]] - Sole delivery vehicle; all features ship as Module Federation remote pages

**Features Implemented**:
- [[user-registration]]
- [[invite-based-signup]]
- [[stripe-user-signup]]
- [[onboarding-flow]]
- [[plan-selection]]
- [[subscription-purchase]]
- [[stepper-navigation]]

**Technologies Used**:
- [[react]]
- [[mobx]]
- [[stripe]]
- [[vite-plugin-federation]]
- [[react-router-dom]]
- [[react-google-recaptcha]]
- [[aws-s3]]

---

## Risks & Mitigation

**Risk 1**: Stripe webhook latency causes the post-payment onboarding step to appear before the subscription is confirmed
- **Impact**: High
- **Probability**: Medium
- **Mitigation**: Poll Stripe subscription status before advancing stepper; show explicit "confirming payment" state

**Risk 2**: Module Federation version mismatch between remote and host shell breaks the flow silently
- **Impact**: High
- **Probability**: Low
- **Mitigation**: Shared dependency versions pinned in federation config; Sentry alerts on remote load failures

**Risk 3**: reCAPTCHA v3 score thresholds block legitimate users in high-risk IP ranges
- **Impact**: Medium
- **Probability**: Low
- **Mitigation**: Fallback to reCAPTCHA v2 challenge for borderline scores; score thresholds configurable without deploy

---

## Dependencies

**External Dependencies**:
- Stripe API and webhook infrastructure
- Google reCAPTCHA service availability
- AWS S3 and CloudFront for static asset delivery

**Internal Dependencies**:
- [[natural-language-data-access]] - Downstream: users completing onboarding gain access to the NL query interface

---

## Progress Updates

### 2026-03-15
Standard and invite sign-up flows deployed to staging. Stepper navigation tested across mobile and desktop viewports. Stripe-linked flow in development.

### 2026-03-19
MobX store architecture refactored to support shared state across flow variants without duplication. On track for April staging deployment of full funnel.

---

## Related

**Projects**: [[ac-module]]
**Features**: [[user-registration]], [[invite-based-signup]], [[stripe-user-signup]], [[onboarding-flow]], [[plan-selection]], [[subscription-purchase]], [[stepper-navigation]], [[analytics-tracking]]
**People**: [[sara-okonkwo]], [[jordan-riley]]
