"""Isolated hourly research process. Never initiate an independent test here."""

from . import integrity, lab, validation


def run():
    lab.live(fetch=True)
    if (validation.HOME / "independent.json").is_file():
        validation.main("monitor")
    if (integrity.STORE / "audit.json").is_file():
        integrity.refresh()


if __name__ == "__main__":
    run()
