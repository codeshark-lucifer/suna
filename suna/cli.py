from threading import Event
from .agent import run
from .config import WORKSPACE


def main(mode="Files"):
    print(f"Suna | {mode} | {WORKSPACE}")
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    history = []
    while True:
        goal = input("\nYou (blank to quit): ").strip()
        if not goal:
            return
        try:
            answer = "".join(run(mode, goal, history, WORKSPACE, Event(),
                                 lambda text: input(text + "\nAllow once? [y/N] ").lower() == "y", print))
            print(answer)
            history = (history + [dict(role="user", content=goal),
                                  dict(role="assistant", content=answer)])[-20:]
        except Exception as exc:
            print("Stopped:", exc)
        if mode == "Desktop":
            return
