# zero-to-one-ai

A hands-on exploration of building useful AI systems from real problems.

This repository documents the journey from experimenting with conversational AI to building working AI applications — starting with a problem I was personally trying to solve:

**How do I find the jobs that are actually worth my time?**

---

# Zero → 1 → N

## Building useful AI from a real problem

Everyone kept saying AI was the next big thing.

I thought, *okay... but what do you actually do with it?*

I didn't know how to build an AI application. I wasn't trying to become a machine-learning engineer. I was an experienced operator with a problem to solve.

I was looking for my next job.

So I started talking to an AI.

At first, it was just a conversation:

> Find me jobs that might be a good fit.

The results weren't great.

So I started teaching it what "good" meant.

Too junior.

Wrong kind of work.

Not actually remote.

I've already seen that one.

That's interesting, even though it isn't an obvious match.

Don't show me that again.

Over time, those conversations became something more.

They became **constraints, preferences, scoring, decision logic and feedback loops.**

Eventually, the conversation became a workflow.

Then the workflow became repeatable.

Then it became an application.

**I had gone from using AI to building with AI.**

This repository documents that journey.

The goal isn't to demonstrate the fanciest AI architecture possible.

It's to demonstrate a more practical skill:

> **Taking something new and ambiguous, figuring out how to make it useful, building the first working version and then turning what works into a system that can scale.**

That's the journey from **0 → 1 → N.**

---

# The first project: Job Needle Finder

Job Needle Finder is an AI-powered job intelligence application.

It evaluates job opportunities against a candidate profile, scores them across multiple dimensions, filters poor fits and presents the results in a decision-oriented dashboard.

The system uses an LLM for reasoning, while the scoring engine applies the defined weighting model separately.

That distinction matters.

**The LLM provides judgment.  
The system provides the decision framework.**

## What it does today

### Initial evaluation

Each opportunity is evaluated against:

- Actual work
- Seniority and scope
- Transferability
- Compensation
- Work model

The system produces:

- An overall score
- A fit assessment
- Strengths
- Concerns
- Dimension-level scores

### Decision dashboard

The Streamlit interface is designed around the questions that actually matter:

**Is this a good fit?**

**Why?**

**Where doesn't it fit?**

**Is it worth pursuing?**

### Deep Dive

For opportunities that deserve more attention, the user can request a second-stage LLM analysis.

The Deep Dive examines:

- Why the opportunity fits
- Where it doesn't fit
- What should be investigated
- The bottom line

This is intentionally separate from the initial evaluation.

The first pass is designed to be fast and decision-oriented.

The second pass goes deeper only when it's useful.

---

# How it evolved

### 0 — The problem

> "I need to find a job."

### 1 — The experiment

> "Let's see if AI can help."

### 2 — The learning loop

> "That's not a good fit. Here's why."

### 3 — The decision framework

Those corrections became structured criteria.

### 4 — The system

Reasoning + scoring + workflow + interface.

### 5 — The next question

The first application exposed a deeper problem:

**An AI system can evaluate opportunities, but it needs a much richer understanding of the person it's evaluating.**

A resume is only one representation of a career.

Different resumes can emphasize different capabilities, accomplishments and experiences. Older resumes may contain important evidence that disappeared from later versions simply because the narrative changed.

That led to the next system.

---


## Try the Career Intelligence interview workflow

Once the source resumes have been analyzed and the synthesis has been built, generate the canonical profile:

```bash
python -m career_intelligence.src.synthesize
python -m career_intelligence.src.profile
```

Launch the evidence-first review and interview interface:

```bash
streamlit run career_intelligence_app.py
```

The workflow checks existing source evidence before asking a question. It asks one focused question only when an observation remains unresolved, and stores the answer as a user-reported interview record rather than silently promoting it to verified experience. See [the workflow guide](docs/cip-interview-workflow.md).

# Career Intelligence

The next stage of the project is a **Career Intelligence Profile (CIP)**.

The goal is not to create another resume.

The goal is to build a persistent, evidence-based understanding of the person behind the resume.

The Career Intelligence system is designed to understand:

- Experience
- Accomplishments
- Capabilities
- Scope
- Evidence
- Development
- Career direction
- Preferences
- Boundaries

The important architectural distinction is that the original documents remain **source artifacts**.

The LLM does not need to permanently "remember" every resume.

Instead:

```text
Source documents
      ↓
Document analysis
      ↓
Structured observations
      ↓
Career Intelligence Profile
      ↓
Applications that use the profile