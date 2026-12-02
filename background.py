"""Noninteractive entry point with rotating logs shared by both launchers."""
import asyncio
import logging
from logging.handlers import RotatingFileHandler
import os

from config import ROOT, TOKEN
from database import Store
from main import polling


class SafeFormat(logging.Formatter):
    def format(self, record):
        value = super().format(record)
        return value.replace(TOKEN, "[token]") if TOKEN else value


def main():
    os.chdir(ROOT)
    directory = ROOT / "logs"
    directory.mkdir(mode=0o700, exist_ok=True)
    handler = RotatingFileHandler(directory / "bot.log", maxBytes=1_000_000,
                                 backupCount=3, encoding="utf-8")
    handler.setFormatter(SafeFormat("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logging.basicConfig(handlers=[handler], level=logging.INFO)
    try:
        asyncio.run(polling(Store()))
    except BaseException:
        logging.exception("Bot jarayoni tugadi")
        raise


if __name__ == "__main__":
    main()
