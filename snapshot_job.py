"""Tira um ciclo de snapshots sem abrir o servidor (usado pelo Agendador do Windows).

Respeita o intervalo configurado (6, 12 ou 24 h): se ainda não deu a hora, não gasta cota.
Use --forcar para rodar mesmo assim.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from radar import config, db, tracker  # noqa: E402

if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    db.init()
    if not config.has_key():
        print("Sem chave do YouTube no .env. Nada a fazer.")
        sys.exit(0)
    if not tracker.due() and "--forcar" not in sys.argv:
        print(f"Ainda não deu {tracker.interval_hours()} h desde o último ciclo. Nada a fazer.")
        sys.exit(0)
    print(tracker.run_cycle())
