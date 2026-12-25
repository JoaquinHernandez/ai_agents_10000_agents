import asyncio
import logging
from src.database import SwarmDB

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s]: %(message)s")
logger = logging.getLogger("Generator")

DIVISIONS = [
    ("corp_ops", "Corporate Operations", ["read_emails", "log_findings"]),
    ("sec_audit", "Security Auditing", ["read_emails", "analyze_metric", "log_findings"]),
    ("fin_risk", "Financial Risk Analysis", ["analyze_metric", "log_findings"]),
    ("cust_care", "Customer Relations", ["read_emails", "send_email", "log_findings"]),
    ("it_infra", "IT & Infrastructure Monitoring", ["analyze_metric", "log_findings"]),
    ("marketing_analytics", "Marketing Intelligence", ["analyze_metric", "log_findings"]),
    ("supply_chain", "Logistics & Supply Chain", ["read_emails", "log_findings"]),
    ("hr_compliance", "HR & Legal Compliance", ["read_emails", "log_findings"]),
    ("rd_engineering", "R&D Software Quality", ["analyze_metric", "log_findings"]),
    ("exec_comms", "Executive Communications", ["read_emails", "send_email", "log_findings"]),
]

DEPTS = [
    "Strategy Planning", "Incident Response", "Billing Verification", "Tier 2 Escalation",
    "Network Health", "Campaign Performance", "Vendor Procurement", "Policy Compliance",
    "Release Gatekeeping", "Client Relations"
]

FUNCTIONS = [
    "Audit Analyst", "Triage Officer", "Verification Agent", "Resolution Specialist",
    "Metric Monitor", "Trend Reporter", "Procurement Liaison", "Validation Auditor",
    "Performance Checker", "Briefing Coordinator"
]


async def main():
    db = SwarmDB()
    await db.clear_all()

    logger.info("Generating 10,000 agent profiles across 10 divisions...")
    agents = []
    batch_size = 500
    agent_id_counter = 1

    for div_slug, div_name, tools in DIVISIONS:
        for d_idx, dept in enumerate(DEPTS):
            for f_idx, func in enumerate(FUNCTIONS):
                for variant in range(1, 11):  # 10 * 10 * 10 * 10 = 10,000 exact agents
                    agent_id = f"agent_{agent_id_counter:05d}"
                    role = f"{dept} {func} (Variant {variant})"
                    goal = f"Evaluate target operational anomaly #{agent_id_counter} and log critical summary findings."

                    agents.append({
                        "agent_id": agent_id,
                        "name": f"{div_name} {role} #{agent_id_counter:05d}",
                        "division": div_slug,
                        "department": dept,
                        "role": role,
                        "goal": goal,
                        "system_prompt": (
                            f"You are specialized in operational checks for {div_name} - {dept}. "
                            f"Focus strictly on assessing the metrics or incoming correspondence. "
                            f"Use allowed tools to verify status, analyze parameters, and record your final answer."
                        ),
                        "allowed_tools": tools,
                    })
                    agent_id_counter += 1

                    if len(agents) >= batch_size:
                        await db.insert_agents_batch(agents)
                        agents.clear()

    if agents:
        await db.insert_agents_batch(agents)

    logger.info("Successfully generated and seeded 10,000 AI Agent profiles in database.")


if __name__ == "__main__":
    asyncio.run(main())
