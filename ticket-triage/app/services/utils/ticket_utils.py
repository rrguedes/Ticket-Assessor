from app.schemas.ticket import TicketData


def normalize_ticket(ticket: TicketData) -> str:
    """Normaliza os dados do ticket em uma string legível, incluindo todos os campos relevantes."""
    _new_line = "\n"
    lines = [
        f"ID: {ticket.ticket_id}",
        f"Type: {ticket.ticket_type or 'N/A'}",
        f"Title: {ticket.title}",
        f"State: {ticket.state or 'N/A'}",
        f"Priority: {ticket.priority or 'N/A'}",
        f"Assigned To: {ticket.assigned_to or 'Unassigned'}",
        f"Story Points: {ticket.story_points if ticket.story_points is not None else 'N/A'}",
        f"Tags: {ticket.tags or 'None'}",
        f"Reproduction Steps: {ticket.repro_steps or '(Nenhum passo de reprodução fornecido)'}",
        f"Fix Description: {ticket.fix_description or '(Nenhuma descrição de correção fornecida)'}",
        f"Description: {ticket.description or '(Nenhuma descrição fornecida)'}",
        f"Acceptance Criteria: {ticket.acceptance_criteria or '(Nenhum critério de aceitação fornecido)'}",
        f"Comments: {_new_line.join(ticket.comments) or '(Nenhum comentário fornecido)'}",
    ]
    if ticket.root_cause_description:
        lines.append(f"Root Cause: {ticket.root_cause_description}")
    return _new_line.join(lines)
