from typing import List, Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Offline Idea-to-Brief Multi-Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    idea: str
    audience: str = "Early-stage builders"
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
    drafts: List[str]
    pros: List[str]
    best_for: List[str]
    not_for: List[str]
    risks: List[str]
    final_brief: str
    steps: List[AgentStep]


def framing_agent(idea: str, audience: str) -> List[str]:
    clean = idea.strip()
    return [
        f"Lean MVP: A 2-week version of '{clean}' focused on one core workflow.",
        f"Guided Assistant: '{clean}' with templates, checklists, and clear next steps.",
        f"Team Edition: '{clean}' with shared history, roles, and exportable briefs.",
    ]


def fit_agent(idea: str, audience: str) -> tuple[List[str], List[str], List[str]]:
    clean = idea.strip()
    pros = [
        f"Cuts time from raw idea to structured scope for {clean}.",
        "Forces trade-off clarity before writing heavy code.",
        "Produces a shareable summary for teammates or stakeholders.",
    ]
    best_for = [
        f"{audience} validating a concept fast",
        "Solo founders preparing a pitch or PRD",
        "Product managers comparing 2-3 directions",
    ]
    not_for = [
        "Teams needing live market data or verified legal/financial numbers",
        "Projects already locked into a strict enterprise spec",
        "Users looking for automated execution rather than planning",
    ]
    return pros, best_for, not_for


def draft_brief_agent(
    idea: str,
    audience: str,
    drafts: List[str],
    pros: List[str],
    best_for: List[str],
    not_for: List[str],
    attempt: int,
    feedback: str,
) -> str:
    clean = idea.strip()
    if attempt == 1:
        return (
            f"Idea: {clean}\n"
            f"Draft: Build a tool for {clean} that does everything for everyone.\n"
            f"Pros: Good idea, very flexible."
        )

    risks_line = "Validate willingness to pay and distribution channel before scaling."
    if feedback:
        risks_line = f"Addressed critique ({feedback}) -> Narrow scope to {drafts[0]}"

    return (
        f"Idea Brief: {clean}\n"
        f"Recommended Draft: {drafts[0]}\n\n"
        f"Key Pros:\n" + "\n".join(f"- {p}" for p in pros) + "\n\n"
        f"Best For:\n" + "\n".join(f"- {b}" for b in best_for) + "\n\n"
        f"Not Ideal For:\n" + "\n".join(f"- {n}" for n in not_for) + "\n\n"
        f"Main Risk / Next Check:\n- {risks_line}\n"
        f"Validation Question: Who will test this in the next 48 hours and what replaces it today?"
    )


def critic_agent(brief: str, attempt: int) -> tuple[bool, int, str]:
    issues: List[str] = []
    if "Not Ideal For:" not in brief:
        issues.append("missing anti-persona (who it is NOT for)")
    if "Main Risk" not in brief:
        issues.append("missing primary risk & validation step")
    if attempt == 1 and len(brief.splitlines()) < 8:
        issues.append("draft is too vague; add scope, audience fit, and trade-offs")

    if not issues:
        return True, 9, "APPROVED — clear drafts, pros, fit boundaries, and validation check."

    score = max(4, 8 - len(issues) * 2)
    return False, score, "; ".join(issues)


@app.post("/api/run", response_model=RunResponse)
def run_agents(req: RunRequest):
    idea = (req.idea or "AI Idea Evaluator").strip()
    audience = (req.audience or "Builders").strip()
    max_retries = max(0, min(3, req.max_retries))

    drafts = framing_agent(idea, audience)
    pros, best_for, not_for = fit_agent(idea, audience)
    risks = [
        "Solving a nice-to-have problem with weak urgency",
        "Over-engineering before confirming real user workflow",
        "Unclear differentiation vs. existing spreadsheets/docs",
    ]

    steps: List[AgentStep] = [
        AgentStep(
            agent="Framing Agent",
            role="Generates initial idea drafts",
            attempt=1,
            status="approved",
            output="\n".join(f"- {d}" for d in drafts),
        ),
        AgentStep(
            agent="Fit & Value Agent",
            role="Extracts pros, best-fit, and exclusions",
            attempt=1,
            status="approved",
            output=(
                "Pros:\n" + "\n".join(f"- {p}" for p in pros) + "\n"
                "Best for:\n" + "\n".join(f"- {b}" for b in best_for) + "\n"
                "Not for:\n" + "\n".join(f"- {n}" for n in not_for)
            ),
        ),
    ]

    feedback = ""
    final_brief = ""

    for attempt in range(1, max_retries + 2):
        brief = draft_brief_agent(idea, audience, drafts, pros, best_for, not_for, attempt, feedback)
        steps.append(
            AgentStep(
                agent="Brief Agent",
                role="Drafts & refines structured brief",
                attempt=attempt,
                status="drafted",
                output=brief,
            )
        )

        approved, score, critique_msg = critic_agent(brief, attempt)
        steps.append(
            AgentStep(
                agent="Critic Agent",
                role="Checks scope, anti-persona & risks",
                attempt=attempt,
                status="approved" if approved else "rejected",
                output=f"{'APPROVED' if approved else 'REJECTED'} (score: {score}/10)",
                feedback=None if approved else critique_msg,
            )
        )

        final_brief = brief
        if approved:
            break
        feedback = critique_msg

    return RunResponse(
        mode="offline-idea-evaluator",
        drafts=drafts,
        pros=pros,
        best_for=best_for,
        not_for=not_for,
        risks=risks,
        final_brief=final_brief,
        steps=steps,
    )