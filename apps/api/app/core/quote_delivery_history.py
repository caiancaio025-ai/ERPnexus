from datetime import UTC, datetime, timedelta

PENDING_LIMIT = timedelta(minutes=10)


def status_at(record, now):
    status = record.get("status")
    if status == "pending" and now - datetime.fromisoformat(record["time"]) > PENDING_LIMIT:
        return "unknown"
    return status


def follow_up_due(record):
    if record.get("status") == "accepted":
        return datetime.fromisoformat(record["time"]) + timedelta(days=3)
    return None


def delivery_record(record, follow_up):
    return record.get("follow_up", {}) if follow_up else record


def save_record(history, address, record, follow_up):
    if follow_up:
        history[address] = {**history[address], "follow_up": record}
    else:
        history[address] = record


def mail_panel(options, history, follow_up=False):
    now = datetime.now(UTC)
    history = history or {}
    if follow_up:
        eligible = {address for address, original in history.items()
                    if (due := follow_up_due(original)) and due <= now}
        options = [contact for contact in options if contact["email"].casefold() in eligible]
        history = {address: original["follow_up"] for address, original in history.items() if original.get("follow_up")}
    return {"contacts": options, "history": [
        {**record, "email": address, "status": status_at(record, now)}
        for address, record in (history or {}).items()
    ]}
