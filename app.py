from typing import List, Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Offline Multi-Agent Post Critic")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    idea: str
    audience: str = "Engineers & Builders"
    max_retries: int = 2


class AgentStep(BaseModel):
    agent: str
    role: str
    attempt: int
    status: str
    output: str
    feedback: Optional[str] = None


class RunResponse(BaseModel):
    mode: str
    angles: List[str]
    final_post: str
    steps: List[AgentStep]


CLICHES = [
    "game changer",
    "change everything",
    "let me know your thoughts",
    "excited to share",
    "revolutionize",
    "synergy",
]


def angle_agent(idea: str, audience: str) -> List[str]:
    clean = idea.strip()
    return [
        f"Contrarian take: Why '{clean}' breaks without strict handoffs",
        f"Field note: Real tradeoff when shipping '{clean}' for {audience}",
        f"Checklist: 3 guardrails before trusting '{clean}'",
    ]


def draft_agent(idea: str, audience: str, angle: str, attempt: int, feedback: str) -> str:
    clean = idea.strip()
    if attempt == 1:
        return (
            f"Excited to share a quick thought on {clean}. "
            f"It's honestly a game changer that can change everything for {audience}. "
            f"Let me know your thoughts!"
        )

    if attempt == 2:
        return (
            f"{angle}.\n\n"
            f"For {audience}, treating {clean} as one giant prompt fails fast.\n"
            f"Splitting it into Angle -> Draft -> Critic keeps outputs grounded.\n\n"
            f"What guardrail do you enforce before shipping?"
        )

    return (
        f"Stop shipping single-prompt demos for {clean}.\n\n"
        f"Target: {audience}\n"
        f"- Angle Agent picks the hook\n"
        f"- Draft Agent writes a tight thesis\n"
        f"- Critic Agent blocks fluff & weak CTAs\n\n"
        f"Tradeoff: extra latency, way fewer generic posts.\n\n"
        f"Which step fails most in your workflows: retrieval, routing, or evals?"
    )


def critic_agent(post: str) -> tuple[bool, int, str]:
    lower = post.lower()
    issues: List[str] = []

    found_cliches = [c for c in CLICHES if c in lower]
    if found_cliches:
        issues.append(f"remove clichés ({', '.join(found_cliches)})")

    if "?" not in post:
        issues.append("add a specific closing question/CTA")

    word_count = len(post.split())
    if word_count < 35:
        issues.append("add concrete technical context/tradeoff")

    if not issues:
        return True, 9, "APPROVED — sharp hook, concrete framing, clear CTA."

    score = max(3, 8 - len(issues) * 2)
    return False, score, "; ".join(issues)


@app.post("/api/run", response_model=RunResponse)
def run_agents(req: RunRequest):
    idea = (req.idea or "AI Agents").strip()
    audience = (req.audience or "Builders").strip()
    max_retries = max(0, min(3, req.max_retries))

    angles = angle_agent(idea, audience)
    steps: List[AgentStep] = [
        AgentStep(
            agent="Angle Agent",
            role="Generates 3 distinct hooks",
            attempt=1,
            status="approved",
            output="\n".join(f"- {a}" for a in angles),
        )
    ]

    feedback = ""
    final_post = ""
    chosen_angle = angles[0]

    for attempt in range(1, max_retries + 2):
        draft = draft_agent(idea, audience, chosen_angle, attempt, feedback)
        steps.append(
            AgentStep(
                agent="Draft Agent",
                role="Drafts & revises post",
                attempt=attempt,
                status="drafted",
                output=draft,
            )
        )

        approved, score, critique_msg = critic_agent(draft)
        steps.append(
            AgentStep(
                agent="Critic Agent",
                role="Enforces anti-fluff & CTA rules",
                attempt=attempt,
                status="approved" if approved else "rejected",
                output=f"{'APPROVED' if approved else 'REJECTED'} (score: {score}/10)",
                feedback=None if approved else critique_msg,
            )
        )

        final_post = draft
        if approved:
            break
        feedback = critique_msg

    return RunResponse(
        mode="offline-rules-engine",
        angles=angles,
        final_post=final_post,
        steps=steps,
    )