"""Valida o Compose sem iniciar contêineres nem carregar o .env do projeto."""

import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


URL = "https://happier.streetdev.com.br"
TESTE = {
    "HANDY_MASTER_SECRET": "teste-master",
    "GITHUB_CLIENT_ID": "teste-id",
    "GITHUB_CLIENT_SECRET": "teste-secret",
}
AMBIENTE = {
    **TESTE,
    "PORT": "3005",
    "HAPPIER_SERVER_FLAVOR": "light",
    "HAPPIER_DB_PROVIDER": "sqlite",
    "HAPPIER_FILES_BACKEND": "local",
    "HAPPIER_SERVER_LIGHT_DATA_DIR": "/data",
    "HAPPIER_PUBLIC_SERVER_URL": URL,
    "HAPPIER_WEBAPP_URL": URL,
    "GITHUB_REDIRECT_URL": URL + "/v1/oauth/github/callback",
    "AUTH_ANONYMOUS_SIGNUP_ENABLED": "false",
    "AUTH_SIGNUP_PROVIDERS": "github",
    "AUTH_REQUIRED_LOGIN_PROVIDERS": "github",
    "AUTH_GITHUB_ALLOWED_USERS": "oldboydev",
    "HAPPIER_FEATURE_ENCRYPTION__STORAGE_POLICY": "required_e2ee",
    "HAPPIER_INSTANCE_PING": "0",
    "HAPPIER_SENTRY_USE_CENTRAL_DSN": "0",
    "HAPPIER_FEATURE_BUG_REPORTS__ENABLED": "0",
    "HAPPIER_FEATURE_PLANS__ENABLED": "0",
    "HAPPIER_FEATURE_SUPPORTER__ENABLED": "0",
    "HAPPIER_SERVER_TRUST_PROXY": "false",
}


def exigir(condicao, mensagem):
    if not condicao:
        raise SystemExit("Falha na validação de " + mensagem)


def validar(modelo):
    exigir(set(modelo["services"]) == {"happier"}, "serviço único")
    s = modelo["services"]["happier"]
    exigir(re.fullmatch(r"happierdev/relay-server:stable@sha256:[0-9a-f]{64}", s["image"]),
           "imagem oficial com digest")
    exigir(not any(s.get(k) for k in ("build", "privileged", "ports", "network_mode")),
           "isolamento do relay")
    exigir(s.get("command") is None and s.get("entrypoint") is None, "inicialização oficial")
    exigir(s["expose"] == ["3005"], "porta interna")
    exigir(s["restart"] == "unless-stopped", "política de reinício")
    exigir(float(s["cpus"]) == 1 and int(s["mem_limit"]) == 2**30, "CPU e memória")
    exigir(s["logging"] == {
        "driver": "json-file", "options": {"max-size": "10m", "max-file": "3"}
    }, "rotação dos logs")
    exigir(set(modelo["volumes"]) == {"happier-data"}, "volume nomeado")
    (volume,) = s["volumes"]
    exigir(volume["type"] == "volume" and volume["source"] == "happier-data"
           and volume["target"] == "/data" and not volume.get("read_only"), "persistência")
    saude = s["healthcheck"]
    teste = ["CMD", "curl", "-fsS", "http://127.0.0.1:3005/ready"]
    exigir(not saude.get("disable") and saude["test"] == teste, "healthcheck")
    for chave, esperado in AMBIENTE.items():
        exigir(s["environment"].get(chave) == esperado, chave)
    exigir(s["environment"] == AMBIENTE, "variáveis de ambiente adicionais")


def main():
    compose = Path(__file__).with_name("compose.yaml").read_bytes()
    # A entrada padrão e a pasta vazia isolam a resolução de arquivos relativos.
    with TemporaryDirectory() as pasta:
        Path(pasta, "vazio.env").touch()
        chaves = ("PATH", "SystemRoot", "ProgramFiles")
        sistema = {k: os.environ[k] for k in chaves if k in os.environ}
        config = os.environ.get("DOCKER_CONFIG") or pasta
        sistema.update(HOME=pasta, USERPROFILE=pasta, DOCKER_CONFIG=os.path.abspath(config))

        def executar(variaveis):
            return subprocess.run(
                ["docker", "compose", "-p", "happier-teste", "--env-file", "vazio.env",
                 "-f", "-", "config", "--format", "json"],
                cwd=pasta, env={**sistema, **variaveis}, input=compose,
                capture_output=True, timeout=30,
            )

        resultado = executar(TESTE)
        exigir(resultado.returncode == 0, "docker compose config (confira o plugin e o YAML)")
        validar(json.loads(resultado.stdout))
        for chave in TESTE:
            sem_chave = TESTE.copy()
            del sem_chave[chave]
            for caso, dados in (("ausente", sem_chave), ("vazia", {**TESTE, chave: ""})):
                erro = executar(dados)
                exigir(erro.returncode != 0 and chave.encode() in erro.stderr, f"{chave} {caso}")
    print("Compose validado. Os 6 testes de variáveis ausentes ou vazias passaram.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.TimeoutExpired):
        raise SystemExit("Não foi possível ler o Compose ou executar o Docker Compose.") from None
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        raise SystemExit("Configuração inesperada na saída do Docker Compose.") from None
