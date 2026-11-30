"""Email architecture: SMTP, MX routing, POP3, and IMAP.

    Workshop / Sandbox
          v
    components.computer_networks.application_services_model + components.computer_networks.dns_model (MX reuse)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.application_services_model import select_preferred_mx, transfer_time_seconds


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "email_problem")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown email_services section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("email_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("email_instances", {})[instance_id] = True


# --- Section 1: The Email Problem (flagship diagram) -----------------------


def _render_email_problem(instance_id: str) -> None:
    st.markdown("#### 📧 Sending an Email Is Not One Protocol")
    guidance_panel.render_task_intro(
        "Trace the full path an email actually takes, from sender to recipient.",
        why="This is one of the biggest 'aha' moments in this Workshop - email is really several different protocols working together, not a single one.",
    )
    _mark_interacted(instance_id)

    st.code(
        "Sender\n  ↓\nMail client\n  ↓\nMail submission/SMTP\n  ↓\nSender mail server\n  ↓\nDNS/MX lookup\n  ↓\n"
        "Recipient mail server\n  ↓\nMailbox\n  ↓\nRecipient client\n  ↓\nIMAP/POP3",
        language=None,
    )
    st.error("**Sending mail (SMTP) and reading mail (IMAP/POP3) are genuinely different protocols, serving genuinely different halves of this journey.**")

    guidance_panel.render_next_step("Start with the sending side: SMTP.")


# --- Section 2: SMTP -----------------------------------------------------


def _render_smtp(instance_id: str) -> None:
    st.markdown("#### 📤 SMTP")
    guidance_panel.render_task_intro(
        "Read through what SMTP actually handles.",
        why="A common misconception is that SMTP is only for sending from an email client - it's actually used at multiple points in the journey.",
    )
    _mark_interacted(instance_id)

    st.info("**SMTP - Simple Mail Transfer Protocol** - handles sending, relaying, and submission roles depending on context.")
    st.error("**Not just \"SMTP is only for sending from an email client.\"** It's also used *between mail servers* for message transfer, not only client-to-server submission.")

    guidance_panel.render_next_step("Learn the actual ports involved - there's more than one, for genuinely different purposes.")


# --- Section 3: SMTP Ports -------------------------------------------------


def _render_smtp_ports(instance_id: str) -> None:
    st.markdown("#### 🔌 SMTP Ports")
    guidance_panel.render_task_intro(
        "Look at three different SMTP-related ports and what each is actually for.",
        why="Treating '25' as the only SMTP port is a common oversimplification.",
    )
    _mark_interacted(instance_id)

    st.table({
        "Port": ["25", "587", "465"],
        "Purpose": ["Server-to-server SMTP relay", "Message submission (client to server)", "Commonly used for implicit-TLS submission in modern deployments, with historical/deployment nuances"],
    })
    st.error("**Port 25 is not the only SMTP port.**")

    guidance_panel.render_next_step("See an actual guided SMTP conversation.")


# --- Section 4: SMTP Message Flow (interactive) ---------------------------


def _render_smtp_message_flow(instance_id: str) -> None:
    st.markdown("#### 💬 SMTP Message Flow")
    key = f"email_{instance_id}_flow"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through a real SMTP conversation.",
            why="These are genuine application-layer response codes - understanding the pattern matters more than memorizing each one.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    exchange = [
        ("Client", "EHLO client.example.com"), ("Server", "250 Hello"),
        ("Client", "MAIL FROM:<alice@example.com>"), ("Server", "250 OK"),
        ("Client", "RCPT TO:<bob@school.edu>"), ("Server", "250 OK"),
        ("Client", "DATA"), ("Server", "354 Start mail input"),
        ("Client", "...message content...\r\n."), ("Server", "250 Message accepted"),
    ]
    for speaker, message in exchange:
        st.code(f"{speaker}: {message}", language=None)

    guidance_panel.render_next_step("Practice reading an SMTP exchange yourself.")


# --- Section 5: SMTP Practice ----------------------------------------------


def _render_smtp_practice(instance_id: str) -> None:
    st.markdown("#### ✍️ SMTP Practice")
    guidance_panel.render_task_intro(
        "A server returns 550. What kind of problem might this represent?",
        why="Recognizing the general category a response code falls into matters more than memorizing every exact code.",
    )
    _mark_interacted(instance_id)

    answer = st.radio("Your answer", ["A temporary, retry-later condition", "A permanent failure, such as mailbox/address rejection", "Successful delivery"], key=f"email_{instance_id}_practice_q", index=None)
    if answer and "permanent" in answer:
        st.success("Correct - 550 commonly indicates a permanent failure such as mailbox/address rejection.")
    elif answer:
        st.error("Not quite - see the explanation below.")

    st.caption("Exact meanings depend on SMTP context - this isn't a universal single-purpose dictionary, but 550-class codes are commonly permanent failures.")

    guidance_panel.render_next_step("See how the sender's mail server actually finds the recipient's mail server in the first place.")


# --- Section 6: Email Routing with DNS -------------------------------------


def _render_email_routing_dns(instance_id: str) -> None:
    st.markdown("#### 🌐 Email Routing with DNS")
    guidance_panel.render_task_intro(
        "alice@example.com sends mail to bob@school.edu. Trace how her mail server finds bob's.",
        why="This connects directly to the DNS Workshop you already completed - MX records are exactly the mechanism.",
    )
    _mark_interacted(instance_id)

    st.code("Mail server needs to find the destination mail service.\n\nDNS query: MX school.edu\nResult: mail.school.edu\n\nSMTP → mail.school.edu", language=None)

    guidance_panel.render_next_step("Learn what happens when a domain has more than one mail server.")


# --- Section 7: MX Record (interactive, reuses select_preferred_mx) --------


def _render_mx_record(instance_id: str) -> None:
    st.markdown("#### 🏷️ MX Record Priority")
    key = f"email_{instance_id}_mx"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different MX priority values and watch which server is actually preferred, genuinely computed.",
            why="Lower priority values are preferred - a detail worth verifying with real numbers, not just memorizing.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    p1 = st.slider("mail1.example.com priority", 0, 30, 10, key=f"{key}_p1")
    p2 = st.slider("mail2.example.com priority", 0, 30, 20, key=f"{key}_p2")
    records = [{"priority": p1, "host": "mail1.example.com"}, {"priority": p2, "host": "mail2.example.com"}]
    preferred = select_preferred_mx(records)
    st.code(f"{p1} {'<' if p1 < p2 else '>' if p1 > p2 else '='} {p2}\n\nPreferred: {preferred['host']} (priority {preferred['priority']})", language=None)
    st.caption("If the preferred server is unavailable, mail delivery may fall back to the other record - exact failover timing/order isn't identical across every real implementation.")

    guidance_panel.render_next_step("With the sending side fully covered, learn how the recipient actually accesses their mail.")


# --- Section 8: POP3 -----------------------------------------------------


def _render_pop3(instance_id: str) -> None:
    st.markdown("#### 📥 POP3")
    guidance_panel.render_task_intro(
        "Read through POP3's design.",
        why="POP3 solves mailbox access with a genuinely different model than IMAP - worth understanding on its own terms first.",
    )
    _mark_interacted(instance_id)

    st.code("Mail server\n  ↓\nPOP3\n  ↓\nClient", language=None)
    st.markdown("- Designed around **downloading/retrieving** mail from a mailbox")
    st.markdown("- Optional retention on the server after download")
    st.markdown("- A simpler mailbox-access model overall")
    st.caption("POP3 isn't \"bad\" - it's a deliberate design, well suited to certain use cases.")

    guidance_panel.render_next_step("Meet the protocol designed for a genuinely different use case: multi-device access.")


# --- Section 9: IMAP -----------------------------------------------------


def _render_imap(instance_id: str) -> None:
    st.markdown("#### 📚 IMAP")
    guidance_panel.render_task_intro(
        "Read through IMAP's design.",
        why="IMAP solves a problem POP3 wasn't designed for: the same mailbox, consistently, across multiple devices.",
    )
    _mark_interacted(instance_id)

    st.code("Mailbox on server\n  ↓         ↓         ↓\nLaptop    Phone    Tablet", language=None)
    st.info("**IMAP** is designed for working with mail stored on the server and **synchronized** across clients - all devices see the same mailbox state.")

    guidance_panel.render_next_step("Compare POP3 and IMAP directly against a real requirement.")


# --- Section 10: IMAP vs. POP3 (interactive) -------------------------------


def _render_imap_vs_pop3(instance_id: str) -> None:
    st.markdown("#### 🆚 IMAP vs. POP3")
    guidance_panel.render_task_intro(
        "\"I want the same mailbox on my laptop and my phone.\" Which protocol actually fits?",
        why="This is exactly the kind of requirement-to-protocol reasoning the rest of this Workshop will keep asking for.",
    )
    _mark_interacted(instance_id)

    answer = st.radio("Which fits better?", ["POP3", "IMAP"], key=f"email_{instance_id}_compare_q", index=None)
    if answer == "IMAP":
        st.success("Correct - IMAP synchronizes mailbox state across devices; POP3's download-oriented model doesn't naturally keep multiple devices in sync.")
    elif answer:
        st.error("Not quite. POP3 primarily follows a download/retrieval-oriented model - IMAP is designed around server-side mailbox synchronization, which is exactly what this requirement needs.")

    st.table({"": ["Model", "Best fit"], "POP3": ["Server-side mailbox → client retrieval/download", "Single-device, download-and-keep-locally use cases"], "IMAP": ["Server-side mailbox → synchronized state", "Multi-device access to the same mailbox"]})

    guidance_panel.render_next_step("Watch the entire email journey play out as one flagship simulation.")


# --- Section 11: Email Architecture Master Simulation ----------------------


def _render_email_master_simulation(instance_id: str) -> None:
    st.markdown("#### 🎬 Email Architecture: Full Journey")
    key = f"email_{instance_id}_master"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through Alice sending mail to Bob, from her laptop all the way to his phone.",
            why="This ties every piece from this section - SMTP, MX, mail servers, IMAP - into one coherent journey.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    steps = [
        ("Alice's laptop", "SMTP submission", "TCP 587"), ("Alice's mail server", "SMTP relay", "TCP 25"),
        ("DNS", "MX lookup for school.edu", "UDP/TCP 53"), ("Bob's mail server", "SMTP delivery", "TCP 25"),
        ("Mailbox", "Message stored", "—"), ("Bob's IMAP client", "IMAP sync", "TCP 143 (or 993 with TLS)"),
    ]
    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2 = st.columns(2)
    if col1.button("▶ Next step", key=f"{key}_next", disabled=step_index >= len(steps) - 1):
        st.session_state[f"{key}_step"] = step_index + 1
        st.rerun()
    if col2.button("↺ Restart", key=f"{key}_restart"):
        st.session_state[f"{key}_step"] = 0
        st.rerun()

    for i, (where, action, transport) in enumerate(steps[:step_index + 1]):
        marker = "→" if i == step_index else "✓"
        st.code(f"{marker} {where}: {action}  [{transport}]", language=None)

    guidance_panel.render_next_step("With email fully covered, connect it back to the HTTP/HTTPS material you already know.")


_SECTION_RENDERERS = {
    "email_problem": _render_email_problem,
    "smtp": _render_smtp,
    "smtp_ports": _render_smtp_ports,
    "smtp_message_flow": _render_smtp_message_flow,
    "smtp_practice": _render_smtp_practice,
    "email_routing_dns": _render_email_routing_dns,
    "mx_record": _render_mx_record,
    "pop3": _render_pop3,
    "imap": _render_imap,
    "imap_vs_pop3": _render_imap_vs_pop3,
    "email_master_simulation": _render_email_master_simulation,
}