"""Isolated hourly research process. Never initiate an independent test here."""

import logging

from . import daily_refresh, forecast_watch, integrity, lab, validation


def run():
    try:
        forecast_watch.run()
    except Exception:
        logging.getLogger(__name__).exception("H4 shadow comparison failed")
    lab.live(fetch=True)
    if (validation.HOME / "independent.json").is_file():
        validation.main("monitor")
    if (integrity.STORE / "audit.json").is_file():
        integrity.refresh()
    daily_refresh.run()


if __name__ == "__main__":
    run()
