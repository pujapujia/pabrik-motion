import logging

# httpx logs every Telegram request URL, which contains the bot token: keep it out of the journal
logging.getLogger("httpx").setLevel(logging.WARNING)
