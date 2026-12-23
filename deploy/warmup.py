"""La première visite, faite par le serveur lui-même au démarrage (entrypoint.sh, étape 64).

Streamlit n'exécute rien tant que personne n'ouvre le site : sans cette visite, la première personne après une mise à jour
attendait la collecte des dépêches et des cours. Ce programme attend que le serveur réponde, ouvre l'accueil comme un
navigateur (WebSocket) et s'arrête à la fin de l'affichage. Une panne ici n'empêche jamais le site de démarrer."""

import asyncio
import os
import sys
import time
import urllib.request

HOST = f"localhost:{os.environ.get('PORT', 8501)}"


def wait_for_server(seconds: float = 90) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            with urllib.request.urlopen(f"http://{HOST}/_stcore/health", timeout=3) as answer:
                if answer.status == 200:
                    return True
        except OSError:
            pass
        time.sleep(0.5)
    return False


async def visit() -> None:
    import websockets
    from streamlit.proto.BackMsg_pb2 import BackMsg
    from streamlit.proto.ForwardMsg_pb2 import ForwardMsg

    async with websockets.connect(f"ws://{HOST}/_stcore/stream", subprotocols=["streamlit"], origin=f"http://{HOST}",
                                  max_size=None, ping_interval=None, user_agent_header="FinVeille-warmup-bot") as ws:
        message = BackMsg()
        message.rerun_script.query_string = ""
        await ws.send(message.SerializeToString())
        while True:
            answer = ForwardMsg()
            answer.ParseFromString(await ws.recv())
            if answer.WhichOneof("type") == "script_finished":
                return


if __name__ == "__main__":
    try:
        if wait_for_server():
            asyncio.run(asyncio.wait_for(visit(), timeout=120))
            print("prechauffage : accueil prêt", flush=True)
    except Exception as error:  # jamais bloquant
        print(f"prechauffage impossible : {type(error).__name__}", file=sys.stderr, flush=True)
