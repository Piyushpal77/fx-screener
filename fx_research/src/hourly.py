"""Isolated hourly research process. Never initiate an independent test here."""

from . import lab, validation


def run():
    lab.live(fetch=True)
    if (validation.HOME / "independent.json").is_file():
        validation.main("monitor")


if __name__ == "__main__":
    run()
