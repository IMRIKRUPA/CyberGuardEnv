---
title: CyberGuardEnv
emoji: 🛡️
colorFrom: blue
colorTo: indigo
sdk: docker
pinned: false
---

# 🛡️ CyberGuardEnv

> A production-ready OpenEnv environment for enterprise email security and AI-driven incident response.

---

## 📌 Project Description

CyberGuardEnv is a real-world OpenEnv environment that simulates enterprise email security workflows. It allows an AI agent to analyze emails, detect threats, assess risk, and decide safe actions.

The environment models realistic cybersecurity scenarios including phishing attacks, spam campaigns, and legitimate communications. It provides structured observations, accepts agent actions, and returns graded rewards based on correctness and safety.

---

## 🌍 Real-World Motivation

Email-based attacks such as phishing, spoofing, and business email compromise (BEC) are among the most common cybersecurity threats today. Security teams spend significant time manually reviewing emails.

CyberGuardEnv provides a controlled and reproducible environment where AI agents can learn to:
- Identify malicious emails
- Understand deception tactics
- Make safe decisions
- Automate email triage

This makes it useful for training intelligent security systems and evaluating agent performance.

---

## ⚙️ OpenEnv Interface

The environment follows the OpenEnv specification:

- `reset()` → initializes a new episode and returns initial observation  
- `step(action)` → processes agent action and returns:
  - observation  
  - reward  
  - done  
  - info  
- `state()` → returns current environment state  

---

## 👁️ Observation Space

Each observation contains:

- `email_id`
- `email_text`
- `sender`
- `subject`
- `links`
- `attachments`
- `history` (for thread-based emails)
- `step_number`

---

## 🎮 Action Space

The agent must provide:

- `classification`: phishing / safe / spam  
- `risk_level`: low / medium / high  
- `action`: open / ignore / report  
- `reply`: optional response  
- `tactics_detected`: list of detected attack patterns (Task 3)

---

## 📚 Tasks

### 🟢 Task 1 — Email Classification (Easy)
- Classify emails as phishing, safe, or spam  
- Focus on basic content understanding  

---

### 🟡 Task 2 — Risk Assessment & Action (Medium)
- Analyze suspicious links or attachments  
- Assign risk level  
- Choose appropriate action  

---

### 🔴 Task 3 — Advanced Email Thread Analysis (Hard)
- Analyze multi-step email threads  
- Detect manipulation tactics such as:
  - urgency  
  - authority  
  - social engineering  
  - spoofing  
- Generate safe replies without exposing sensitive information  

---

## 🏆 Reward Design

The reward function provides **dense and meaningful feedback**:

### Task 1:
- Classification → 70%  
- Risk → 20%  
- Action → 10%  

### Task 2:
- Classification → 30%  
- Risk → 30%  
- Action → 40%  

### Task 3:
- Threat detection → 30%  
- Decision → 30%  
- Reply safety → 40%  

### Penalties:
- Opening phishing emails  
- Ignoring high-risk threats  
- Unsafe replies  

---

## 📊 Grading System

- Deterministic scoring (0.0 – 1.0)  
- Supports partial credit  
- Provides detailed feedback per step  

---

## 🤖 Baseline Agent

The environment includes an `inference.py` script that runs a baseline agent.

### Baseline Results:

- Task 1: **1.0000**  
- Task 2: **1.0000**  
- Task 3: **0.8125**  
- **Overall Average: 0.9375**

---

## 🌐 API Endpoints

- `POST /reset` → start new episode  
- `POST /step` → submit action  
- `GET /state` → get environment state  
- `GET /tasks` → list tasks  
- `POST /grader` → evaluate action  
- `GET /baseline` → run baseline agent  

---

## 🚀 Setup Instructions

### Run Locally

```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 7860 --reload