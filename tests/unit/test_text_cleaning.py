from src.services.text_cleaning import remover_numeracao_linhas


def test_remove_numeros_isolados():
    assert remover_numeracao_linhas("Texto um\n1\nTexto dois\n2") == "Texto um\nTexto dois"


def test_remove_numeros_no_inicio_em_sequencia():
    texto = "15 atividades no projeto\n16 curso encontrarem\n17 | choque de horário\n18 — assunto"
    assert remover_numeracao_linhas(texto).split("\n") == [
        "atividades no projeto",
        "curso encontrarem",
        "choque de horário",
        "assunto",
    ]


def test_aceita_numero_lido_errado_pelo_ocr():
    texto = "17 uma linha\n118 outra linha\n19 mais uma"
    assert remover_numeracao_linhas(texto).split("\n") == ["uma linha", "outra linha", "mais uma"]


def test_preserva_numero_que_faz_parte_do_texto():
    texto = "A reunião ocorreu em\n10 de abril de 2024 e aprovou\n2 solicitações de discentes"
    # 10 e 2 não estão em sequência
    assert remover_numeracao_linhas(texto) == texto


def test_preserva_numero_de_quatro_digitos():
    assert (
        remover_numeracao_linhas("2024 foi um ano\n2025 também") == "2024 foi um ano\n2025 também"
    )
