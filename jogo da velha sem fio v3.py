# =========================================================
# PROJETO 2 - JOGO DA VELHA NRF24
# ETAPA 15 - passo 2
# DEDUPLICAÇÃO SOMENTE DE JOGADAS
# BRILHO REDUZIDO
# =========================================================

from machine import Pin, SPI, SoftI2C, ADC
from nrf24l01 import NRF24L01
import ssd1306
import neopixel
import time


# =========================================================
# CONFIGURAÇÃO DO JOGADOR: True para sero primeiro jogador, e False para ser o segundo jogador
# =========================================================

SOU_JOGADOR_1 = False

# =========================================================
# OLED
# =========================================================

i2c = SoftI2C(sda=Pin(2), scl=Pin(3))
oled = ssd1306.SSD1306_I2C(128, 64, i2c)

def display(a, b="", c=""):

    oled.fill(0)

    oled.text(a, 0, 0)
    oled.text(b, 0, 20)
    oled.text(c, 0, 40)

    oled.show()


# =========================================================
# MATRIZ DE LED
# =========================================================

matriz = neopixel.NeoPixel(Pin(7), 25)

# Conversão XY -> índice físico
def idx(x, y):

    if y == 1 or y == 3:
        return y * 5 + x

    return y * 5 + (4 - x)


# =========================================================
# CORES
# =========================================================

# Grade
LINHA = (3, 3, 3)

# Cursor
CURSOR = (0, 3, 0)

# Jogadores
AZUL = (0, 0, 3)
VERMELHO = (3, 0, 0)

# Falha
ERRO = (3, 0, 0)

PRETO = (0, 0, 0)

# =========================================================
# DESENHO
# =========================================================

def draw(cx, cy, cursor=True):

    matriz.fill(PRETO)

    # -----------------------------------------------------
    # GRADE
    # -----------------------------------------------------

    # Verticais
    for y in range(5):

        matriz[idx(1, y)] = LINHA
        matriz[idx(3, y)] = LINHA

    # Horizontais
    for x in range(5):

        matriz[idx(x, 1)] = LINHA
        matriz[idx(x, 3)] = LINHA

    # -----------------------------------------------------
    # PEÇAS
    # -----------------------------------------------------

    for y in range(3):
        for x in range(3):

            i = idx(x * 2, y * 2)

            if tab[y][x] == 1:
                matriz[i] = AZUL

            elif tab[y][x] == 2:
                matriz[i] = VERMELHO

    # -----------------------------------------------------
    # CURSOR
    # -----------------------------------------------------

    if cursor and cursor_visivel:
        matriz[idx(cx, cy)] = CURSOR

    matriz.write()


# =========================================================
# JOYSTICK
# =========================================================

jx = ADC(27)
jy = ADC(26)

def d(v):

    if v < 20000:
        return 1

    if v > 45000:
        return -1

    return 0


# =========================================================
# BOTÃO
# =========================================================

btn = Pin(10, Pin.IN, Pin.PULL_UP)


# =========================================================
# IDENTIFICAÇÃO
# =========================================================

ME = 1 if SOU_JOGADOR_1 else 2
OTHER = 2 if ME == 1 else 1


# =========================================================
# CONTADOR DE SEQUÊNCIA
# =========================================================

tx_seq = 0 if SOU_JOGADOR_1 else 128

last_move_seq = -1

rx_ok = 0
rx_dup = 0

heartbeat_rx = 0
move_count = 0
remote_move_count = 0

divergencia_count = 0
sync_enviado = False

"""
waiting_ack = False

pending_x = 0
pending_y = 0

pending_seq = 0

ack_timeout = 0

ack_retry_count = 0

pending_packet = None
"""
# =========================================================
# TIPOS DE PACOTE
# =========================================================

MAGIC = 0xBD

PKT_HEARTBEAT = 0
PKT_JOGADA = 1
PKT_RESET = 2
PKT_ACK = 3
PKT_SYNC = 4
#PKT_ACK_MOVE = 5

PROTO_SIZE = 8


# =========================================================
# BUILDER DE PACOTES
# =========================================================

def build_packet(pkt_type, data1=0, data2=0, flags=0):

    global tx_seq

    seq = tx_seq & 0xFF

    checksum = (
        MAGIC ^
        pkt_type ^
        seq ^
        ME ^
        data1 ^
        data2 ^
        flags
    ) & 0xFF

    packet = bytes([
        MAGIC,
        pkt_type,
        seq,
        ME,
        data1,
        data2,
        flags,
        checksum
    ])

    tx_seq += 1

    return packet


# =========================================================
# PARSER DE PACOTES
# =========================================================

def parse_packet(msg):

    if not msg:
        return None

    if len(msg) != PROTO_SIZE:
        return None

    magic = msg[0]

    if magic != MAGIC:
        return None

    pkt_type = msg[1]
    seq = msg[2]
    player = msg[3]
    data1 = msg[4]
    data2 = msg[5]
    flags = msg[6]
    checksum = msg[7]

    calc = (
        magic ^
        pkt_type ^
        seq ^
        player ^
        data1 ^
        data2 ^
        flags
    ) & 0xFF

    if checksum != calc:
        return None

    return {
        "type": pkt_type,
        "seq": seq,
        "player": player,
        "data1": data1,
        "data2": data2,
        "flags": flags
    }


# =========================================================
# NRF24L01
# =========================================================

spi = SPI(
    0,
    sck=Pin(18),
    mosi=Pin(19),
    miso=Pin(16)
)

csn = Pin(17, Pin.OUT)
ce = Pin(20, Pin.OUT)

rf = NRF24L01(
    spi,
    csn,
    ce,
    payload_size=8
)
# =========================================================
# CANAIS DE COMUNICAÇÃO (ENDEREÇOS NRF24)
# =========================================================
#
# Cada dupla deve utilizar um par exclusivo de endereços.
#
# DUPLA 1
# TX = E1 F0 F0 F0 F0
# RX = D2 F0 F0 F0 F0
#
# DUPLA 2
# TX = E3 F0 F0 F0 F0
# RX = D4 F0 F0 F0 F0
#
# DUPLA 3
# TX = E5 F0 F0 F0 F0
# RX = D6 F0 F0 F0 F0
#
# DUPLA 4
# TX = E7 F0 F0 F0 F0
# RX = D8 F0 F0 F0 F0
#
# DUPLA 5
# TX = E9 F0 F0 F0 F0
# RX = DA F0 F0 F0 F0
#
# DUPLA 6
# TX = EB F0 F0 F0 F0
# RX = DC F0 F0 F0 F0
#
# =========================================================

tx = b"\xe1\xf0\xf0\xf0\xf0"
rx = b"\xd2\xf0\xf0\xf0\xf0"

rf.open_tx_pipe(tx)
rf.open_rx_pipe(1, rx)

rf.start_listening()


# =========================================================
# TEMPO DE RESPOSTA
# =========================================================

tempo_envio = 0
tempo_resposta = 0
medicao_ativa = False

def classificar_tempo(t):

    if t < 50:
        return "RAPIDO"

    elif t < 150:
        return "OK"

    else:
        return "LENTO"


# =========================================================
# TABULEIRO
# =========================================================

tab = [[0] * 3 for _ in range(3)]

# Cursor começa no centro
cx, cy = 2, 2

dxp = 0
dyp = 0

# Jogador 1 começa
turn = SOU_JOGADOR_1

winner = 0

# =========================================================
# CRONÔMETRO
# =========================================================

tempo_j1 = 0
tempo_j2 = 0

inicio_turno = time.ticks_ms()

# =========================================================
# CURSOR PISCANTE
# =========================================================

cursor_visivel = True

ultimo_blink = time.ticks_ms()


# =========================================================
# ANTIFALHA
# =========================================================

ultimo_pacote = time.ticks_ms()

TIMEOUT_CONEXAO = 15000

conexao_perdida = False

ultimo_heartbeat = time.ticks_ms()

INTERVALO_HEARTBEAT = 3000

ultimo_reset_radio = 0

# =========================================================
# VERIFICAÇÃO DE VITÓRIA
# =========================================================

def win(t):

    for i in range(3):

        # linhas
        if t[i][0] == t[i][1] == t[i][2] != 0:
            return t[i][0]

        # colunas
        if t[0][i] == t[1][i] == t[2][i] != 0:
            return t[0][i]

    # diagonais
    if t[0][0] == t[1][1] == t[2][2] != 0:
        return t[0][0]

    if t[0][2] == t[1][1] == t[2][0] != 0:
        return t[0][2]

    return 0


# =========================================================
# EMPATE
# =========================================================

def full():

    for y in range(3):
        for x in range(3):

            if tab[y][x] == 0:
                return False

    return True

def encode_board():

    value = 0

    shift = 0

    for y in range(3):
        for x in range(3):

            v = tab[y][x]

            value |= (v & 0x03) << shift

            shift += 2

    return value


def decode_board(value):

    shift = 0

    for y in range(3):
        for x in range(3):

            tab[y][x] = (
                (value >> shift) & 0x03
            )

            shift += 2


# =========================================================
# HEARTBEAT
# =========================================================

def enviar_heartbeat():

    global ultimo_heartbeat
    
    if time.ticks_diff(
        time.ticks_ms(),
        ultimo_heartbeat
    ) > INTERVALO_HEARTBEAT:

        try:

            rf.stop_listening()

            print("ENVIANDO HB")

            rf.send(
                build_packet(
                    PKT_HEARTBEAT,
                    move_count
                )
            )

        except Exception as e:

            print("ERRO HB:", e)

        finally:

            rf.start_listening()
           
        ultimo_heartbeat = time.ticks_ms()

# =========================================================
# RESET DE LINK
# =========================================================

def reset_link():
    pass
    
# =========================================================
# RESET DO RADIO
# =========================================================

def reset_radio():

    global rf

    print("RESET RADIO")

    try:
        rf.stop_listening()
    except:
        pass

    try:
        rf = NRF24L01(
            spi,
            csn,
            ce,
            payload_size=8
        )

        rf.open_tx_pipe(tx)
        rf.open_rx_pipe(1, rx)

        rf.start_listening()

    except Exception as e:

        print("ERRO RESET RADIO:", e)

# =========================================================
# LOOP PRINCIPAL
# =========================================================

while True:

    # =====================================================
    # RECEPÇÃO NRF
    # =====================================================

    if rf.any():

        raw = rf.recv()

        parsed = parse_packet(raw)

        if parsed is None:
            continue

        ultimo_pacote = time.ticks_ms()

        if conexao_perdida:

            print("LINK RESTAURADO")

            reset_link()

        conexao_perdida = False

        tipo = parsed["type"]

        # =================================================
        # HEARTBEAT
        # =================================================

        if tipo == PKT_HEARTBEAT:

            heartbeat_rx += 1

            remote_move_count = parsed["data1"]

            print(
                "HB",
                parsed["player"],
                "REM",
                remote_move_count,
                "LOC",
                move_count
            )
            
            if remote_move_count != move_count:

                divergencia_count += 1

                print(
                    "DIVERGENCIA",
                    divergencia_count,
                    "REM=",
                    remote_move_count,
                    "LOC=",
                    move_count
                )

                if (
                    divergencia_count >= 3 and
                    move_count > remote_move_count and
                    not sync_enviado
                ):

                    print("ENVIANDO SYNC")

                    board = encode_board()

                    b0 = board & 0xFF
                    b1 = (board >> 8) & 0xFF
                    b2 = (board >> 16) & 0xFF

                    try:

                        rf.stop_listening()

                        rf.send(
                            build_packet(
                                PKT_SYNC,
                                b0,
                                b1,
                                b2
                            )
                        )

                        sync_enviado = True

                    except Exception as e:

                        print("ERRO SYNC:", e)

                    finally:

                        rf.start_listening()

            else:

                divergencia_count = 0
                sync_enviado = False

        # =================================================
        # JOGADA
        # =================================================

        elif tipo == PKT_JOGADA:

            seq = parsed["seq"]

            if seq == last_move_seq:

                rx_dup += 1

                continue

            last_move_seq = seq

            rx_ok += 1

            gx = parsed["data1"]
            gy = parsed["data2"]

            if tab[gy][gx] == 0:

                tab[gy][gx] = OTHER

                move_count += 1

                tempo_gasto = time.ticks_diff(
                    time.ticks_ms(),
                    inicio_turno
                )

                if OTHER == 1:
                    tempo_j1 += tempo_gasto
                else:
                    tempo_j2 += tempo_gasto

                inicio_turno = time.ticks_ms()

                winner = win(tab)

                if winner != 0:

                    print("VITORIA RECEBIDA")

                    draw(cx, cy, False)

                    time.sleep_ms(1000)

                elif full():

                    print("EMPATE RECEBIDO")

                    draw(cx, cy, False)

                    time.sleep_ms(1000)

                else:

                    turn = True

                tempo_resposta = time.ticks_diff(
                    time.ticks_ms(),
                    tempo_envio
                )

        elif tipo == PKT_SYNC:

            board = (
                parsed["data1"] |
                (parsed["data2"] << 8) |
                (parsed["flags"] << 16)
            )

            decode_board(board)

            print("SYNC RECEBIDO")
            print("BOARD =", board)
            print(tab)
            print("WIN =", win(tab))
            
            winner_sync = win(tab)

            if winner_sync != 0:

                winner = winner_sync
                
            elif full():

                winner = -1
            
            move_count = 0
            
            for y in range(3):
                for x in range(3):

                    if tab[y][x] != 0:
                        move_count += 1

            remote_move_count = move_count
            
            # Recalcula turno

            if move_count % 2 == 0:

                turn = SOU_JOGADOR_1

            else:

                turn = not SOU_JOGADOR_1
            
            divergencia_count = 0

            sync_enviado = False
            
            print("TABULEIRO SINCRONIZADO")

    # =====================================================
    # HEARTBEAT
    # =====================================================

    enviar_heartbeat()
    
    # =====================================================
    # DETECÇÃO DE FALHA
    # =====================================================

    if time.ticks_diff(
        time.ticks_ms(),
        ultimo_pacote
    ) > TIMEOUT_CONEXAO:

        if not conexao_perdida:

            print("TIMEOUT LINK")

            reset_radio()

            ultimo_reset_radio = time.ticks_ms()

        conexao_perdida = True


    # =====================================================
    # CONEXÃO PERDIDA
    # =====================================================

    if conexao_perdida:

        if time.ticks_diff(
            time.ticks_ms(),
            ultimo_reset_radio
        ) > 5000:

            reset_radio()

            ultimo_reset_radio = time.ticks_ms()

        display(
            "SEM CONEXAO",
            "AGUARDANDO",
            "RECONEXAO"
        )

        matriz.fill(ERRO)
        matriz.write()

        time.sleep_ms(100)

        continue


    # =====================================================
    # LEITURA JOYSTICK
    # =====================================================

    dx = d(jx.read_u16())
    dy = d(jy.read_u16())

    if dx != dxp:

        if dx == 1:
            cx = min(4, cx + 2)

        elif dx == -1:
            cx = max(0, cx - 2)

    if dy != dyp:

        if dy == 1:
            cy = min(4, cy + 2)

        elif dy == -1:
            cy = max(0, cy - 2)

    dxp = dx
    dyp = dy


    # =====================================================
    # JOGADA LOCAL
    # =====================================================

    if btn.value() == 0 and turn:
        
        print("BOTAO")

        gx = cx // 2
        gy = cy // 2
        
        print(
            "TX JOGADA",
            gx,
            gy
        )

        if tab[gy][gx] == 0:

            try:

                rf.stop_listening()

                tempo_envio = time.ticks_ms()
                
                packet = build_packet(
                    PKT_JOGADA,
                    gx,
                    gy
                )

                rf.send(packet)
                
                tab[gy][gx] = ME

                move_count += 1

                tempo_gasto = time.ticks_diff(
                    time.ticks_ms(),
                    inicio_turno
                )

                if ME == 1:
                    tempo_j1 += tempo_gasto
                else:
                    tempo_j2 += tempo_gasto

                inicio_turno = time.ticks_ms()

                turn = False

                print("MARCADA LOCAL")
                
                print(
                    "TX OK",
                    gx,
                    gy
                )

            except Exception as e:

                print("ERRO TX:", e)

            finally:

                rf.start_listening()

            time.sleep_ms(300)


    # =====================================================
    # VERIFICAÇÃO DE FIM
    # =====================================================

    winner = win(tab)

    if winner != 0:
        
        board = encode_board()

        # garante propagação da última jogada

        for _ in range(5):

            try:

                rf.stop_listening()

                rf.send(
                    build_packet(
                        PKT_SYNC,
                        board & 0xFF,
                        (board >> 8) & 0xFF,
                        (board >> 16) & 0xFF
                    )
                )

            except Exception as e:

                print("ERRO SYNC FINAL:", e)

            finally:

                rf.start_listening()

            time.sleep_ms(200)

        if winner == ME:

            display(
                "VOCE",
                "VENCEU"
            )

        else:

            display(
                "VOCE",
                "PERDEU"
            )

        time.sleep(5)

        tab = [[0] * 3 for _ in range(3)]
        
        move_count = 0
        remote_move_count = 0
        divergencia_count = 0
        sync_enviado = False

        turn = SOU_JOGADOR_1

        winner = 0
        
    elif full():
        
        board = encode_board()

        # garante propagação da última jogada

        for _ in range(5):

            try:

                rf.stop_listening()

                rf.send(
                    build_packet(
                        PKT_SYNC,
                        board & 0xFF,
                        (board >> 8) & 0xFF,
                        (board >> 16) & 0xFF
                    )
                )

            except Exception as e:

                print("ERRO SYNC FINAL:", e)

            finally:

                rf.start_listening()

            time.sleep_ms(200)

        if tempo_j1 < tempo_j2:

            display(
                "EMPATE",
                "J1 MAIS",
                "RAPIDO"
            )

        elif tempo_j2 < tempo_j1:

            display(
                "EMPATE",
                "J2 MAIS",
                "RAPIDO"
            )

        else:

            display(
                "EMPATE",
                "TEMPOS",
                "IGUAIS"
            )

        time.sleep(5)

        tab = [[0] * 3 for _ in range(3)]
        
        move_count = 0
        remote_move_count = 0
        divergencia_count = 0
        sync_enviado = False

        turn = SOU_JOGADOR_1

    # =====================================================
    # CURSOR PISCANTE
    # =====================================================

    if time.ticks_diff(
        time.ticks_ms(),
        ultimo_blink
    ) > 400:

        cursor_visivel = not cursor_visivel

        ultimo_blink = time.ticks_ms()

    # =====================================================
    # OLED STATUS
    # =====================================================
    """
    if waiting_ack:

        display(
            "AGUARDANDO",
            "CONFIRMACAO",
            "ACK"
        )

        draw(cx, cy)

        time.sleep_ms(120)

        continue
    """
    if turn:
        display(
            "SUA VEZ",
            "J1:{} J2:{}".format(
                tempo_j1 // 1000,
                tempo_j2 // 1000
            ),
            classificar_tempo(tempo_resposta)
        )

    else:
        display(
            "VEZ OPONENTE",
            "J1:{} J2:{}".format(
                tempo_j1 // 1000,
                tempo_j2 // 1000
            ),
            classificar_tempo(tempo_resposta)
        )
    
    # =====================================================
    # DESENHO
    # =====================================================

    draw(cx, cy)

    time.sleep_ms(30)
