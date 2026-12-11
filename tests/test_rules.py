from aulasense import rules


def test_co2_niveles():
    assert rules.evaluar_metrica("co2", 700).nivel == "OK"
    assert rules.evaluar_metrica("co2", 1200).nivel == "ADVERTENCIA"
    assert rules.evaluar_metrica("co2", 1600).nivel == "CRITICO"


def test_temperatura_baja_es_advertencia():
    assert rules.evaluar_metrica("temperatura", 16).nivel == "ADVERTENCIA"


def test_indice_confort_ideal_y_malo():
    ideal = {"co2": 600, "temperatura": 22, "humedad": 50, "ruido": 50}
    malo = {"co2": 1800, "temperatura": 30, "humedad": 85, "ruido": 80}
    assert rules.indice_confort(ideal) == 100
    assert rules.indice_confort(malo) < 20


def test_nivel_global_toma_el_peor():
    evs = rules.evaluar_lectura({"co2": 1600, "temperatura": 22, "humedad": 50, "ruido": 50})
    assert rules.nivel_global(evs) == "CRITICO"


def test_histeresis_evita_alertas_intermitentes():
    # Venía en ADVERTENCIA con 1010 ppm y baja a 980: sigue en ADVERTENCIA (dentro del 5 %)
    assert rules.con_histeresis("co2", 980, "ADVERTENCIA") == "ADVERTENCIA"
    # Baja a 900 ppm: ya se considera normalizado
    assert rules.con_histeresis("co2", 900, "ADVERTENCIA") == "OK"
    # Subir de nivel siempre es inmediato
    assert rules.con_histeresis("co2", 1600, "OK") == "CRITICO"
