# AI-Powered Career Guidance Bot

Cloud-native Telegram bot that helps students choose a career path: it analyzes interests, skills and goals, recommends career fields, identifies skill gaps, builds personalized learning roadmaps and answers career questions.

**Group members:** Aleena Siddique (INFT231101039), Saba Maqbool (INFT231101093)

## Architecture

```
Student --> Telegram app --> Telegram Bot API <--(long polling)-- Docker container on AWS EC2
                                                                   |-- bot.py   (handlers, onboarding flow)
                                                                   |-- llm.py   (Google Gemini API)
                                                                   '-- store.py (SQLite on a Docker volume)
```

- **Frontend:** Telegram bot (long polling, so no public port or domain is needed).
- **AI backend:** Python service calling the Gemini API with a career-counselor system prompt plus the student's profile and recent chat history.
- **Containerization:** multi-stage Dockerfile (builder stage installs dependencies, slim runtime stage runs as a non-root user) and docker-compose with a persistent volume.
- **Cloud:** AWS EC2 (Ubuntu) running Docker, with `restart: unless-stopped` for self-healing.

## Features

| Command | What it does |
|---|---|
| /start | 3-question onboarding (interests, skills, goals) and first career recommendations |
| /careers | Recommended career fields |
| /skills | Skills to develop (gap analysis) |
| /roadmap | 12-month personalized learning roadmap |
| /profile, /reset | View or delete saved data |
| any text | Career Q&A with conversation context |

## Setup

1. Create a bot with **@BotFather** on Telegram and copy the token.
2. Get a free Gemini API key at https://aistudio.google.com/apikey.
3. `cp .env.example .env` and fill in both values.

### Run locally

```bash
docker compose up -d --build
docker compose logs -f
```

## Deploy on AWS EC2

1. **Launch instance:** AWS Console > EC2 > Launch instance. Ubuntu 22.04/24.04, `t3.micro` or `t2.micro` (free tier), create a key pair, security group allowing **SSH (22) from your IP only**. No other inbound ports are needed (polling is outbound only).
2. **Connect:** `ssh -i your-key.pem ubuntu@<EC2-public-IP>`
3. **Install Docker:**
   ```bash
   sudo apt update && sudo apt install -y docker.io docker-compose-v2 git
   sudo usermod -aG docker ubuntu && newgrp docker
   ```
4. **Get the code:** `git clone <your-repo-url> careerbot && cd careerbot`
5. **Add secrets:** `cp .env.example .env && nano .env`
6. **Start:** `docker compose up -d --build`
7. **Verify:** `docker compose ps`, `docker compose logs -f`, then message your bot on Telegram.
8. **Update later:** `git pull && docker compose up -d --build`

### High availability and scalability notes (for your report)

- `restart: unless-stopped` restarts the container after crashes and EC2 reboots.
- For more availability, build and push the image to **Amazon ECR** and run it on **ECS Fargate** or an EC2 Auto Scaling group; switch from polling to **webhooks** behind an Application Load Balancer for multiple replicas, and move SQLite to **Amazon RDS/DynamoDB**.

## Project files

`bot.py` (Telegram handlers) | `llm.py` (Gemini client) | `store.py` (profiles and history) | `Dockerfile` | `docker-compose.yml` | `.env.example`
