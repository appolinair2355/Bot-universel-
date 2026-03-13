#!/usr/bin/env python3
"""
Bot Telegram de Prediction - v10.0
- Prédictions basées uniquement sur le fichier importé par l'admin
- 20 phrases de sagesse/confiance envoyées aléatoirement toutes les heures
- Reset automatique à la réception du numéro 1440
- 5 formats × 6 langues, vérifications configurables, canal dynamique
"""
import os
import sys
import asyncio
import logging
import re
import random
import io
import json
from datetime import datetime, timedelta
from aiohttp import web
from telethon import TelegramClient, events
from telethon.sessions import StringSession

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

# ============================================================
# CONFIGURATION DE BASE
# ============================================================

API_ID = 29177661
API_HASH = "a8639172fa8d35dbfd8ea46286d349ab"
BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '7653246287:AAH7-HVGo9EqUo8DWfhnleZSN3Y8Gp5_Nfg')

SOURCE_CHANNEL_ID = -1002682552255
PREDICTION_CHANNEL_ID = -1003430118891
ADMIN_ID = 1190237801
PORT = int(os.getenv('PORT', 10000))

EXCLUDED_NUMBERS = set(
    list(range(1086, 1091)) +
    list(range(1266, 1271)) +
    list(range(1386, 1391))
)

PREDICTION_TIMEOUT = 10

# ============================================================
# FORMAT & LANGUE DES MESSAGES (5 formats × 6 langues)
# ============================================================

current_format = 1
current_language = 'fr'
admin_dialog_state = {}

LANGUAGES = {
    'fr': '🇫🇷 Français',
    'en': '🇬🇧 English',
    'es': '🇪🇸 Español',
    'de': '🇩🇪 Deutsch',
    'ru': '🇷🇺 Русский',
    'ar': '🇸🇦 العربية',
}

TRANSLATIONS = {
    'bot_name':   {'fr': '🤖 Bot Prédiction', 'en': '🤖 Prediction Bot',
                   'es': '🤖 Bot Predicción', 'de': '🤖 Vorhersage-Bot',
                   'ru': '🤖 Бот №2',          'ar': '🤖 بوت التوقع'},
    'prediction': {'fr': 'Prédiction',  'en': 'Prediction',  'es': 'Predicción',
                   'de': 'Vorhersage',  'ru': 'Прогноз',     'ar': 'توقع'},
    'game':       {'fr': 'Jeu',   'en': 'Game',  'es': 'Juego',
                   'de': 'Spiel', 'ru': 'Игра',  'ar': 'لعبة'},
    'suit':       {'fr': 'Costume', 'en': 'Suit',  'es': 'Palo',
                   'de': 'Farbe',  'ru': 'Масть', 'ar': 'لون'},
    'status':     {'fr': 'Statut', 'en': 'Status',  'es': 'Estado',
                   'de': 'Status', 'ru': 'Статус',  'ar': 'حالة'},
    'pending':    {'fr': '⏳ En attente', 'en': '⏳ Pending',    'es': '⏳ Pendiente',
                   'de': '⏳ Ausstehend', 'ru': '⏳ Ожидание',   'ar': '⏳ انتظار'},
    'won':        {'fr': 'GAGNÉ',    'en': 'WON',       'es': 'GANADO',
                   'de': 'GEWONNEN', 'ru': 'ВЫИГРАНО',  'ar': 'فاز'},
    'lost':       {'fr': '❌ PERDU',    'en': '❌ LOST',     'es': '❌ PERDIDO',
                   'de': '❌ VERLOREN', 'ru': '❌ ПРОИГРАНО','ar': '❌ خسر'},
    'expired':    {'fr': '⏹️ Expiré',     'en': '⏹️ Expired',   'es': '⏹️ Expirado',
                   'de': '⏹️ Abgelaufen', 'ru': '⏹️ Истекло',   'ar': '⏹️ انتهى'},
    'signal':     {'fr': 'SIGNAL', 'en': 'SIGNAL', 'es': 'SEÑAL',
                   'de': 'SIGNAL', 'ru': 'СИГНАЛ', 'ar': 'إشارة'},
    'target':     {'fr': 'Cible',  'en': 'Target',  'es': 'Objetivo',
                   'de': 'Ziel',   'ru': 'Цель',    'ar': 'هدف'},
    'result':     {'fr': 'Résultat', 'en': 'Result', 'es': 'Resultado',
                   'de': 'Ergebnis', 'ru': 'Результат', 'ar': 'نتيجة'},
    'bet':        {'fr': 'Mise',   'en': 'Bet',    'es': 'Apuesta',
                   'de': 'Einsatz','ru': 'Ставка', 'ar': 'رهان'},
}

FORMAT_NAMES = {
    1: {'fr': 'Classique',    'en': 'Classic',       'es': 'Clásico',
        'de': 'Klassisch',    'ru': 'Классик',       'ar': 'كلاسيكي'},
    2: {'fr': 'Professionnel','en': 'Professional',  'es': 'Profesional',
        'de': 'Professionell','ru': 'Проф.',         'ar': 'احترافي'},
    3: {'fr': 'Emoji Riche',  'en': 'Emoji Rich',    'es': 'Rico en Emojis',
        'de': 'Emoji-Reich',  'ru': 'Эмодзи',        'ar': 'غني بالإيموجي'},
    4: {'fr': 'Minimaliste',  'en': 'Minimal',       'es': 'Minimalista',
        'de': 'Minimal',      'ru': 'Минимал',       'ar': 'بسيط'},
    5: {'fr': 'Sportif',      'en': 'Sports',        'es': 'Deportivo',
        'de': 'Sportlich',    'ru': 'Спортивный',    'ar': 'رياضي'},
}

# ============================================================
# VÉRIFICATIONS CONFIGURABLES
# ============================================================

MAX_CHECKS = 4

WIN_EMOJIS = [
    '✅0️⃣','✅1️⃣','✅2️⃣','✅3️⃣','✅4️⃣',
    '✅5️⃣','✅6️⃣','✅7️⃣','✅8️⃣','✅9️⃣','✅🔟'
]

# ============================================================
# CANAL DYNAMIQUE
# ============================================================

active_prediction_channel = PREDICTION_CHANNEL_ID

# ============================================================
# PHRASES DE CONFIANCE / SAGESSE (envoyées toutes les heures)
# ============================================================

PHRASES = [
    "✨ La confiance en soi est la première condition du succès. Croyez en votre chemin, chaque pas compte. — avec la permission de Kouamé Sossou",
    "🌟 Celui qui avance avec foi déplace des montagnes. Votre persévérance est votre plus grande force. — avec la permission de Kouamé Sossou",
    "💎 L'or ne se révèle qu'après avoir traversé le feu. Vos épreuves forgent votre grandeur. — avec la permission de Kouamé Sossou",
    "🌅 Chaque aube est une nouvelle chance offerte par la vie. Saisissez-la avec gratitude et détermination. — avec la permission de Kouamé Sossou",
    "🦁 Le lion ne se retourne pas quand le chien aboie. Gardez les yeux sur votre objectif, rien d'autre. — avec la permission de Kouamé Sossou",
    "🌊 L'eau qui coule finit toujours par trouver son chemin. La patience est la sagesse des forts. — avec la permission de Kouamé Sossou",
    "🔥 Celui qui s'allume lui-même éclaire aussi les autres. Soyez la lumière que le monde attend. — avec la permission de Kouamé Sossou",
    "🌱 Un arbre ne tombe pas du premier coup de hache. Continuez, la réussite récompense la constance. — avec la permission de Kouamé Sossou",
    "🏆 Les vainqueurs ne sont pas ceux qui ne tombent jamais, mais ceux qui se relèvent à chaque chute. — avec la permission de Kouamé Sossou",
    "🌙 Même la nuit la plus sombre finit par céder la place à l'aurore. Tenez bon, votre moment viendra. — avec la permission de Kouamé Sossou",
    "⚡ La force ne vient pas de ce que tu peux faire — elle vient de vaincre ce que tu pensais ne pas pouvoir faire. — avec la permission de Kouamé Sossou",
    "🎯 Visez la lune : même si vous manquez, vous atterrirez parmi les étoiles. Gardez haut vos ambitions. — avec la permission de Kouamé Sossou",
    "🌺 La rose qui naît parmi les épines est la plus appréciée. Vos défis font de vous quelqu'un d'exceptionnel. — avec la permission de Kouamé Sossou",
    "🦅 L'aigle ne s'inquiète pas de l'avis des poules. Volez à votre propre altitude, sans regard en arrière. — avec la permission de Kouamé Sossou",
    "💪 Le succès n'est pas final, l'échec n'est pas fatal. Ce qui compte, c'est le courage de continuer. — avec la permission de Kouamé Sossou",
    "🌍 Un seul pas dans la bonne direction vaut mieux que mille intentions. Agissez, le reste suivra. — avec la permission de Kouamé Sossou",
    "🕊️ La paix intérieure est la victoire la plus difficile à remporter et la plus précieuse à garder. — avec la permission de Kouamé Sossou",
    "🔑 La clé du succès se forge dans la discipline silencieuse des jours ordinaires. Ne relâchez jamais l'effort. — avec la permission de Kouamé Sossou",
    "🌠 Ceux qui croient en la beauté de leurs rêves sont ceux qui bâtissent le monde de demain. Rêvez grand. — avec la permission de Kouamé Sossou",
    "🏛️ La sagesse n'est pas de connaître toutes les réponses, mais de savoir poser les bonnes questions. Restez humble et curieux. — avec la permission de Kouamé Sossou",
]

# ============================================================
# VARIABLES GLOBALES
# ============================================================

bot_client = None

# ── Fichier de persistance des données importées ──
DATA_FILE = 'imported_data.json'

def save_imported_data():
    """Sauvegarde imported_data sur disque pour survivre aux redémarrages."""
    try:
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(bot_state['imported_data'], f, ensure_ascii=False)
        logger.info(f"💾 Données sauvegardées ({len(bot_state['imported_data'])} numéros)")
    except Exception as e:
        logger.error(f"❌ Erreur sauvegarde données: {e}")

def load_imported_data():
    """Charge imported_data depuis le disque au démarrage."""
    if not os.path.exists(DATA_FILE):
        return {}
    try:
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        # Les clés JSON sont des strings, on les reconvertit en int
        data = {int(k): v for k, v in raw.items()}
        logger.info(f"📂 Données chargées depuis disque: {len(data)} numéros")
        return data
    except Exception as e:
        logger.error(f"❌ Erreur chargement données: {e}")
        return {}

bot_state = {
    'last_source_number': 0,
    'last_prediction_number': None,
    'predictions_history': [],
    'imported_data': load_imported_data(),  # chargé depuis disque au démarrage
    'is_stopped': False,
    'stop_end': None,
    'phrase_task': None,
    'last_processed_trigger': 0,
}

verification_state = {
    'predicted_number': None,
    'predicted_suit': None,
    'current_check': 0,
    'message_id': None,
    'channel_id': None,
    'status': None,
    'base_game': None,
    'timestamp': None
}

stats_bilan = {
    'total': 0, 'wins': 0, 'losses': 0,
    'win_details': {},
    'loss_details': {'❌': 0}
}

# ============================================================
# FORMAT_PREDICTION (5 formats × 6 langues)
# ============================================================

def format_prediction(number, suit, status=None):
    lang = current_language
    fmt = current_format
    t = TRANSLATIONS

    if status is None or status == 'pending':
        status_text = t['pending'][lang]
    elif status in WIN_EMOJIS:
        status_text = f"{status} {t['won'][lang]}"
    elif status == '❌':
        status_text = t['lost'][lang]
    elif status == '⏹️':
        status_text = t['expired'][lang]
    else:
        status_text = status

    if fmt == 1:
        return (
            f"{t['bot_name'][lang]}\n"
            f"🎰 {t['prediction'][lang]} #{number}\n"
            f"🎯 {t['suit'][lang]}: {suit}\n"
            f"📊 {t['status'][lang]}: {status_text}"
        )
    elif fmt == 2:
        sep = "━━━━━━━━━━━━━"
        return (
            f"{sep}\n"
            f"🏆 {t['bot_name'][lang].upper()}\n"
            f"{sep}\n"
            f"🎰 {t['game'][lang]}: #{number}\n"
            f"🃏 {t['suit'][lang]}: {suit}\n"
            f"⚡ {t['status'][lang]}: {status_text}\n"
            f"{sep}"
        )
    elif fmt == 3:
        return (
            f"🔥🎰🔥 {t['prediction'][lang].upper()} 🔥🎰🔥\n"
            f"🎮 #{number}\n"
            f"🎨 {t['suit'][lang]}: {suit}\n"
            f"✨ {t['status'][lang]}: {status_text} 💫"
        )
    elif fmt == 4:
        return (
            f"📍 #{number} → {suit}\n"
            f"{status_text}"
        )
    elif fmt == 5:
        return (
            f"⚡ {t['signal'][lang].upper()} ⚡\n"
            f"🎯 {t['target'][lang]}: #{number}\n"
            f"♠️ {t['bet'][lang]}: {suit}\n"
            f"🏁 {t['result'][lang]}: {status_text}"
        )
    else:
        return (
            f"{t['bot_name'][lang]}\n"
            f"🎰 {t['prediction'][lang]} #{number}\n"
            f"🎯 {t['suit'][lang]}: {suit}\n"
            f"📊 {t['status'][lang]}: {status_text}"
        )


def format_preview_for_display(fmt_num, lang):
    global current_format, current_language
    old_fmt, old_lang = current_format, current_language
    current_format = fmt_num
    current_language = lang
    preview = format_prediction(1234, '❤️', 'pending')
    current_format = old_fmt
    current_language = old_lang
    return preview

# ============================================================
# IMPORT NUMÉRO-COSTUME (.txt / .pdf)
# ============================================================

SUIT_ALIASES = {
    '❤': '❤️', '♥': '❤️', '♥️': '❤️',
    'coeur': '❤️', 'cœur': '❤️', 'heart': '❤️', 'rouge': '❤️', 'red': '❤️',
    '♦': '♦️', 'carreau': '♦️', 'diamond': '♦️',
    '♣': '♣️', 'trefle': '♣️', 'trèfle': '♣️', 'club': '♣️', 'clubs': '♣️',
    '♠': '♠️', 'pique': '♠️', 'spade': '♠️', 'spades': '♠️',
    '❤️': '❤️', '♦️': '♦️', '♣️': '♣️', '♠️': '♠️',
}

def normalize_suit(raw):
    raw = raw.strip()
    if raw in SUIT_ALIASES:
        return SUIT_ALIASES[raw]
    if raw.lower() in SUIT_ALIASES:
        return SUIT_ALIASES[raw.lower()]
    return None

def parse_number_suit_text(text):
    """
    Parser flexible : extrait numéro + costume dans n'importe quel ordre,
    avec n'importe quels séparateurs ou texte autour.
    Supporte aussi plusieurs paires sur la même ligne.
    """
    results = {}
    errors = []

    SUIT_PATTERN = (
        r'(❤️|❤|♥️|♥|♦️|♦|♣️|♣|♠️|♠'
        r'|coeur|cœur|heart|rouge|red'
        r'|carreau|diamond'
        r'|trefle|trèfle|club|clubs'
        r'|pique|spade|spades)'
    )
    NUMBER_PATTERN = r'(\d{1,4})'

    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue

        found_in_line = False

        # Tentative 1 : numéro PUIS costume (avec séparateur optionnel)
        for m in re.finditer(
            NUMBER_PATTERN + r'\s*[-,|:;.]?\s*' + SUIT_PATTERN,
            line, re.IGNORECASE
        ):
            number = int(m.group(1))
            raw_suit = m.group(2)
            if number < 1 or number > 1440:
                continue
            suit = normalize_suit(raw_suit)
            if suit:
                results[number] = suit
                found_in_line = True

        # Tentative 2 : costume PUIS numéro (ex: ❤️ 23)
        for m in re.finditer(
            SUIT_PATTERN + r'\s*[-,|:;.]?\s*' + NUMBER_PATTERN,
            line, re.IGNORECASE
        ):
            raw_suit = m.group(1)
            number = int(m.group(2))
            if number < 1 or number > 1440:
                continue
            suit = normalize_suit(raw_suit)
            if suit and number not in results:
                results[number] = suit
                found_in_line = True

        if not found_in_line:
            errors.append(f"Ligne {lineno} ignorée: «{line[:50]}»")

    return results, errors

def parse_number_suit_pdf(file_bytes):
    try:
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        all_text = "".join(page.extract_text() + "\n" for page in reader.pages)
        return parse_number_suit_text(all_text)
    except Exception as e:
        return {}, [f"Erreur lecture PDF: {e}"]

# ============================================================
# FONCTIONS UTILITAIRES
# ============================================================

def extract_game_number(message):
    match = re.search(r"#N\s*(\d+)", message, re.IGNORECASE)
    if match:
        return int(match.group(1))
    for pattern in [r"^#(\d+)", r"N\s*(\d+)", r"Numéro\s*(\d+)", r"Game\s*(\d+)"]:
        match = re.search(pattern, message, re.IGNORECASE)
        if match:
            return int(match.group(1))
    return None

def get_last_digit(number):
    return number % 10

def extract_suits_from_first_group(message_text):
    matches = re.findall(r"\(([^)]+)\)", message_text)
    if not matches:
        return []
    first_group = matches[0]
    normalized = first_group.replace('❤️', '♥️').replace('❤', '♥️')
    suits = []
    for suit in ['♥️', '♠️', '♦️', '♣️']:
        if suit in normalized:
            suits.append(suit)
    return suits

def is_message_editing(message_text):
    return message_text.strip().startswith('⏰')

def is_message_finalized(message_text):
    return '✅' in message_text or '🔰' in message_text


def reset_verification_state():
    global verification_state
    verification_state = {
        'predicted_number': None,
        'predicted_suit': None,
        'current_check': 0,
        'message_id': None,
        'channel_id': None,
        'status': None,
        'base_game': None,
        'timestamp': None
    }

def do_bot_reset():
    """
    Reset complet déclenché par le numéro 1440.
    Conserve : active_prediction_channel, current_format, current_language.
    """
    global stats_bilan
    bot_state['last_source_number'] = 0
    bot_state['last_prediction_number'] = None
    bot_state['predictions_history'] = []
    bot_state['imported_data'] = {}
    bot_state['last_processed_trigger'] = 0
    reset_verification_state()
    stats_bilan = {'total': 0, 'wins': 0, 'losses': 0, 'win_details': {}, 'loss_details': {'❌': 0}}
    save_imported_data()  # efface aussi le fichier disque
    logger.info("🔄 Reset complet effectué (déclencheur #1440)")

# ============================================================
# SERVEUR WEB
# ============================================================

async def handle_health(request):
    status = "STOPPED" if bot_state['is_stopped'] else "RUNNING"
    last = bot_state['last_source_number']
    pred = verification_state['predicted_number'] or 'Libre'
    imported = len(bot_state['imported_data'])
    return web.Response(
        text=f"Bot {status} | Source: #{last} | Pred: #{pred} | Import: {imported} numéros",
        status=200
    )

async def start_web_server():
    app = web.Application()
    app.router.add_get('/', handle_health)
    app.router.add_get('/health', handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', PORT)
    await site.start()
    logger.info(f"🌐 Serveur web port {PORT}")
    return runner

# ============================================================
# PHRASES DE SAGESSE — ENVOI TOUTES LES HEURES
# ============================================================

async def send_hourly_phrases():
    """Envoie une phrase aléatoire de la liste toutes les heures."""
    used = []
    while True:
        await asyncio.sleep(3600)  # 1 heure
        available = [p for p in PHRASES if p not in used]
        if not available:
            used = []
            available = PHRASES[:]
        phrase = random.choice(available)
        used.append(phrase)
        try:
            await bot_client.send_message(active_prediction_channel, f"💬 {phrase}")
            logger.info("💬 Phrase de sagesse envoyée")
        except Exception as e:
            logger.error(f"Erreur envoi phrase: {e}")

# ============================================================
# SYSTÈME D'ARRÊT TEMPORAIRE (sans blagues)
# ============================================================

async def start_temporary_stop(minutes):
    if bot_state['is_stopped']:
        await bot_client.send_message(ADMIN_ID, "⚠️ Arrêt temporaire déjà en cours!")
        return False
    bot_state['is_stopped'] = True
    bot_state['stop_end'] = datetime.now() + timedelta(minutes=minutes)
    if verification_state['predicted_number'] is not None:
        reset_verification_state()
    msg = (
        f"🛑 **ARRÊT TEMPORAIRE ACTIVÉ**\n\n"
        f"⏱️ Durée: {minutes} minutes\n"
        f"🎰 Prédictions: ARRÊTÉES"
    )
    await bot_client.send_message(active_prediction_channel, msg)
    await bot_client.send_message(ADMIN_ID, f"🛑 Arrêt temporaire démarré ({minutes} min)")
    logger.info(f"🛑 Arrêt temporaire démarré: {minutes} min")
    return True

async def stop_temporary_stop():
    if not bot_state['is_stopped']:
        return False
    bot_state['is_stopped'] = False
    bot_state['stop_end'] = None
    msg = (
        "✅ **ARRÊT TEMPORAIRE TERMINÉ**\n\n"
        "🤖 Le bot reprend les prédictions!\n"
        "🎰 Bonne chance à tous! 🍀"
    )
    await bot_client.send_message(active_prediction_channel, msg)
    await bot_client.send_message(ADMIN_ID, "✅ Arrêt temporaire terminé - Prédictions relancées")
    logger.info("✅ Arrêt temporaire terminé")
    return True

# ============================================================
# SYSTÈME DE PRÉDICTION (basé sur données importées)
# ============================================================

async def check_prediction_timeout(current_game):
    if verification_state['predicted_number'] is None:
        return False
    predicted_num = verification_state['predicted_number']
    if current_game > predicted_num + PREDICTION_TIMEOUT:
        logger.warning(f"⏰ PRÉDICTION #{predicted_num} EXPIRÉE (actuel: #{current_game})")
        try:
            updated_text = format_prediction(predicted_num, verification_state['predicted_suit'], "⏹️")
            await bot_client.edit_message(
                verification_state['channel_id'],
                verification_state['message_id'],
                updated_text
            )
            await bot_client.send_message(ADMIN_ID, f"⚠️ Prédiction #{predicted_num} expirée. Système libéré.")
        except Exception as e:
            logger.error(f"Erreur mise à jour expiration: {e}")
        reset_verification_state()
        return True
    return False

async def send_prediction(target_game, predicted_suit, base_game):
    if bot_state['is_stopped']:
        logger.info("🛑 Prédiction bloquée: arrêt temporaire en cours")
        return False
    if verification_state['predicted_number'] is not None:
        logger.error(f"⛔ BLOQUÉ: Prédiction #{verification_state['predicted_number']} déjà en cours!")
        await bot_client.send_message(ADMIN_ID,
            f"⚠️ Double prédiction bloquée! #{target_game} ignoré.")
        return False
    try:
        prediction_text = format_prediction(target_game, predicted_suit, "pending")
        sent_msg = await bot_client.send_message(active_prediction_channel, prediction_text)
        verification_state.update({
            'predicted_number': target_game,
            'predicted_suit': predicted_suit,
            'current_check': 0,
            'message_id': sent_msg.id,
            'channel_id': active_prediction_channel,
            'status': 'pending',
            'base_game': base_game,
            'timestamp': datetime.now()
        })
        bot_state['last_prediction_number'] = target_game
        bot_state['last_processed_trigger'] = base_game
        bot_state['predictions_history'].append({
            'number': target_game,
            'suit': predicted_suit,
            'trigger': base_game,
            'timestamp': datetime.now().strftime('%H:%M:%S')
        })
        logger.info(f"🚀 PRÉDICTION #{target_game} ({predicted_suit}) [déclencheur #{base_game}]")
        return True
    except Exception as e:
        logger.error(f"❌ Erreur envoi prédiction: {e}")
        return False

async def update_prediction_status(status):
    global stats_bilan
    if verification_state['predicted_number'] is None:
        return False
    try:
        predicted_num = verification_state['predicted_number']
        predicted_suit = verification_state['predicted_suit']
        updated_text = format_prediction(predicted_num, predicted_suit, status)
        await bot_client.edit_message(
            verification_state['channel_id'],
            verification_state['message_id'],
            updated_text
        )
        if status in WIN_EMOJIS:
            stats_bilan['total'] += 1
            stats_bilan['wins'] += 1
            stats_bilan['win_details'][status] = stats_bilan['win_details'].get(status, 0) + 1
            logger.info(f"🎉 #{predicted_num} GAGNÉ ({status})")
        elif status == '❌':
            stats_bilan['total'] += 1
            stats_bilan['losses'] += 1
            stats_bilan['loss_details']['❌'] = stats_bilan['loss_details'].get('❌', 0) + 1
            logger.info(f"💔 #{predicted_num} PERDU")
        reset_verification_state()
        return True
    except Exception as e:
        logger.error(f"❌ Erreur mise à jour statut: {e}")
        return False

async def process_verification_step(game_number, message_text):
    if verification_state['predicted_number'] is None:
        return
    predicted_num = verification_state['predicted_number']
    predicted_suit = verification_state['predicted_suit']
    current_check = verification_state['current_check']
    expected_number = predicted_num + current_check
    if game_number != expected_number:
        logger.warning(f"⚠️ Reçu #{game_number} != attendu #{expected_number}")
        return
    suits = extract_suits_from_first_group(message_text)
    predicted_normalized = predicted_suit.replace('❤️', '♥️').replace('❤', '♥️')
    logger.info(f"🔍 Check #{game_number}: groupe={suits}, attendu={predicted_suit}")
    if predicted_normalized in suits:
        status = WIN_EMOJIS[current_check] if current_check < len(WIN_EMOJIS) else WIN_EMOJIS[-1]
        logger.info(f"🎉 GAGNÉ au check {current_check}")
        await update_prediction_status(status)
        return
    if current_check < MAX_CHECKS - 1:
        verification_state['current_check'] += 1
        next_num = predicted_num + verification_state['current_check']
        logger.info(f"❌ Check {current_check} échoué, prochain: #{next_num}")
    else:
        logger.info(f"💔 PERDU après {MAX_CHECKS} vérification(s)")
        await update_prediction_status("❌")

async def launch_post_verification_prediction():
    if verification_state['predicted_number'] is not None:
        return
    last_game = bot_state['last_source_number']
    if last_game <= bot_state['last_processed_trigger']:
        return
    await check_and_launch_prediction(last_game, force_check=True)

def get_next_prediction_info():
    """
    Retourne (target_num, suit, trigger_num) de la prochaine prédiction à venir,
    ou None si aucune disponible.
    Le déclencheur d'un numéro N est N-2 (source doit atteindre N-2 pour prédire N).
    """
    current_pred = verification_state['predicted_number']
    last_src = bot_state['last_source_number']

    if current_pred is not None:
        # Chercher la première entrée après la prédiction active
        for num in sorted(bot_state['imported_data'].keys()):
            if num > current_pred and num not in EXCLUDED_NUMBERS:
                return (num, bot_state['imported_data'][num], num - 2)
    else:
        # Chercher la prochaine dont le déclencheur n'est pas encore passé
        for num in sorted(bot_state['imported_data'].keys()):
            if num in EXCLUDED_NUMBERS:
                continue
            trigger = num - 2
            if trigger > last_src:
                return (num, bot_state['imported_data'][num], trigger)
    return None


async def check_and_launch_prediction(game_number, force_check=False):
    if bot_state['is_stopped']:
        return
    if not force_check and game_number <= bot_state['last_processed_trigger']:
        return

    if not bot_state['imported_data']:
        logger.info("ℹ️ Aucune donnée importée — prédiction impossible")
        return

    await check_prediction_timeout(game_number)
    if verification_state['predicted_number'] is not None:
        return

    # Logique de déclencheur : source = N → prédire N+2 si dans la base
    target_num = game_number + 2
    if target_num in EXCLUDED_NUMBERS:
        bot_state['last_processed_trigger'] = game_number
        return

    suit = bot_state['imported_data'].get(target_num)
    if suit is None:
        logger.info(f"ℹ️ #{game_number} — #{target_num} absent de la base")
        bot_state['last_processed_trigger'] = game_number
        return

    await send_prediction(target_num, suit, game_number)

# ============================================================
# TRAITEMENT DES MESSAGES SOURCE
# ============================================================

async def process_source_message(event, is_edit=False):
    try:
        message_text = event.message.message
        game_number = extract_game_number(message_text)
        if game_number is None:
            return

        is_editing = is_message_editing(message_text)
        is_finalized = is_message_finalized(message_text)
        log_type = "ÉDITÉ" if is_edit else "NOUVEAU"
        log_status = "⏰" if is_editing else ("✅" if is_finalized else "📝")
        logger.info(f"📩 {log_status} {log_type}: #{game_number} (_{get_last_digit(game_number)})")

        bot_state['last_source_number'] = game_number

        # ── Reset automatique sur #1440 ──
        if game_number == 1440:
            do_bot_reset()
            await bot_client.send_message(
                ADMIN_ID,
                "🔄 **RESET AUTOMATIQUE**\n\n"
                "Numéro #1440 reçu — toutes les données ont été réinitialisées.\n"
                "✅ Conservé: canal de prédiction, format et langue.\n"
                "⚠️ Pensez à importer un nouveau fichier via /import."
            )
            return

        if verification_state['predicted_number'] is not None:
            predicted_num = verification_state['predicted_number']
            current_check = verification_state['current_check']
            expected_number = predicted_num + current_check

            if game_number > predicted_num + PREDICTION_TIMEOUT:
                await check_prediction_timeout(game_number)
                if verification_state['predicted_number'] is None:
                    await check_and_launch_prediction(game_number)
            elif game_number == expected_number:
                if is_editing and not is_finalized:
                    return
                if is_finalized or not is_editing:
                    await process_verification_step(game_number, message_text)
                    if verification_state['predicted_number'] is None:
                        await asyncio.sleep(1)
                        await launch_post_verification_prediction()
                    return
                return
            else:
                logger.info(f"⏭️ Attente #{expected_number}, reçu #{game_number}")
            return

        await check_and_launch_prediction(game_number)

    except Exception as e:
        logger.error(f"❌ Erreur traitement message: {e}")
        import traceback
        logger.error(traceback.format_exc())

# ============================================================
# COMMANDES ADMIN
# ============================================================

async def handle_admin_commands(event):
    global current_format, current_language, admin_dialog_state
    global active_prediction_channel, MAX_CHECKS

    if event.sender_id != ADMIN_ID:
        return

    text = event.message.text.strip() if event.message.text else ''
    parts = text.split()
    cmd = parts[0].lower() if parts else ''

    # ── Dialogue interactif /setformat ──
    if admin_dialog_state.get('step') == 'format':
        if text.isdigit() and 1 <= int(text) <= 5:
            chosen = int(text)
            admin_dialog_state = {'step': 'language', 'chosen_format': chosen}
            preview = format_preview_for_display(chosen, current_language)
            lang_lines = "\n".join([f"  {code} → {name}" for code, name in LANGUAGES.items()])
            await event.respond(
                f"✅ Format {chosen} sélectionné: **{FORMAT_NAMES[chosen][current_language]}**\n\n"
                f"📌 Aperçu:\n```\n{preview}\n```\n\n"
                f"🌐 **Choisissez la langue:**\n{lang_lines}"
            )
        else:
            await event.respond("❌ Répondez avec un chiffre 1-5, ou /cancel pour annuler.")
        return

    if admin_dialog_state.get('step') == 'language':
        lang_input = text.lower().strip()
        lang_list = list(LANGUAGES.keys())
        if lang_input.isdigit() and 1 <= int(lang_input) <= len(lang_list):
            lang_input = lang_list[int(lang_input) - 1]
        if lang_input in LANGUAGES:
            chosen_fmt = admin_dialog_state.get('chosen_format', current_format)
            current_format = chosen_fmt
            current_language = lang_input
            admin_dialog_state = {}
            preview = format_prediction(1234, '❤️', 'pending')
            await event.respond(
                f"✅ **Configuration sauvegardée!**\n\n"
                f"📋 Format: {chosen_fmt} — {FORMAT_NAMES[chosen_fmt][lang_input]}\n"
                f"🌐 Langue: {LANGUAGES[lang_input]}\n\n"
                f"📌 Aperçu:\n```\n{preview}\n```"
            )
        else:
            codes = ", ".join(LANGUAGES.keys())
            await event.respond(f"❌ Code invalide. Codes: {codes} ou chiffre 1-{len(LANGUAGES)}. /cancel pour annuler.")
        return

    # ── Confirmation mode import (remplacer ou fusionner) ──
    if admin_dialog_state.get('step') == 'confirm_mode':
        lower = text.lower().strip()
        if lower in ('oui', 'o', 'yes', 'y', 'remplacer', 'replace'):
            admin_dialog_state = {'step': 'waiting_file', 'mode': 'replace'}
            await event.respond(
                "🔄 **Mode: Remplacement**\n\n"
                "L'ancien stock sera effacé et remplacé.\n\n"
                "📎 Envoyez votre fichier (.txt ou .pdf) ou tapez les paires directement."
            )
        elif lower in ('non', 'n', 'no', 'fusionner', 'merge', 'ajouter'):
            admin_dialog_state = {'step': 'waiting_file', 'mode': 'merge'}
            await event.respond(
                "➕ **Mode: Fusion**\n\n"
                "Les nouveaux numéros seront ajoutés à l'ancien stock.\n"
                "Les numéros identiques seront mis à jour vers le nouveau costume.\n\n"
                "📎 Envoyez votre fichier (.txt ou .pdf) ou tapez les paires directement."
            )
        else:
            await event.respond("❓ Répondez **oui** (remplacer l'ancien stock) ou **non** (fusionner avec l'ancien). /cancel pour annuler.")
        return

    # ── Texte inline pendant l'attente d'un fichier ──
    if admin_dialog_state.get('step') == 'waiting_file' and text and not text.startswith('/'):
        await process_inline_import(event, text)
        return

    if cmd == '/cancel':
        admin_dialog_state = {}
        await event.respond("❌ Dialogue annulé.")
        return

    try:
        # ────────────────────────────────────────────────────
        if cmd == '/start':
            imported_count = len(bot_state['imported_data'])
            await event.respond(
                "🤖 **Bot Prédiction v10.0**\n\n"
                "**📂 Données:**\n"
                f"/import — uploader fichier .txt, .pdf ou texte direct\n"
                f"/showimport — voir les numéros importés ({imported_count} actuellement)\n"
                f"/next — prochaine prédiction + son déclencheur\n\n"
                "**🎨 Messages:**\n"
                "/setformat — format (1-5) et langue\n\n"
                "**📡 Canal:**\n"
                "/setchannel <id> — rediriger les prédictions\n"
                "/resetchannel — remettre le canal par défaut\n\n"
                "**🔍 Vérifications:**\n"
                f"/setchecks <n> — 1 à 10 (actuel: {MAX_CHECKS})\n\n"
                "**⏸️ Contrôle:**\n"
                "/stop <min> — arrêt temporaire\n"
                "/stopnow — reprendre immédiatement\n\n"
                "**🔧 Utilitaires:**\n"
                "/reset — reset complet\n"
                "/forceunlock — débloquer une prédiction\n"
                "/status — état du système\n"
                "/info — état détaillé\n"
                "/bilan — statistiques\n\n"
                "**🔄 Reset auto:** à la réception du numéro #1440"
            )

        # ── Import fichier ou message direct ──
        elif cmd == '/import':
            existing_count = len(bot_state['imported_data'])
            if existing_count > 0:
                # Demander remplacer ou fusionner
                admin_dialog_state = {'step': 'confirm_mode'}
                await event.respond(
                    f"⚠️ **Vous avez déjà {existing_count} numéros en stock.**\n\n"
                    f"Que voulez-vous faire avec les nouvelles données ?\n\n"
                    f"  • Tapez **oui** → 🔄 Remplacer l'ancien stock par le nouveau\n"
                    f"  • Tapez **non** → ➕ Fusionner ancien + nouveau\n"
                    f"    _(si un numéro est en doublon, le nouveau costume s'applique)_\n\n"
                    f"/cancel pour annuler."
                )
            else:
                admin_dialog_state = {'step': 'waiting_file', 'mode': 'replace'}
                await event.respond(
                    "📂 **Import de liste numéro-costume**\n\n"
                    "Envoyez vos données de **3 façons** :\n\n"
                    "**① Fichier .txt ou .pdf** — uploadez directement\n\n"
                    "**② Message texte direct** — tapez ici les paires :\n"
                    "```\n"
                    "1234 ❤️\n"
                    "1236-♦️\n"
                    "1238,♣️\n"
                    "1240: ♠️\n"
                    "```\n\n"
                    "**③ Format mixte accepté :**\n"
                    "`numéro` puis costume séparés par espace, tiret, virgule ou deux-points\n\n"
                    "🃏 **Costumes reconnus :**\n"
                    "  ❤️ coeur heart rouge\n"
                    "  ♦️ carreau diamond\n"
                    "  ♣️ trefle club\n"
                    "  ♠️ pique spade\n\n"
                    "/cancel pour annuler."
                )

        # ── Afficher les données importées ──
        elif cmd == '/showimport':
            data = bot_state['imported_data']
            if not data:
                await event.respond(
                    "📭 **Aucune donnée importée.**\n\n"
                    "Utilisez /import pour charger un fichier .txt ou .pdf."
                )
                return
            sorted_items = sorted(data.items())
            page_size = 50
            pages = [sorted_items[i:i+page_size] for i in range(0, len(sorted_items), page_size)]
            if len(parts) >= 2 and parts[1].isdigit():
                page_idx = int(parts[1]) - 1
            else:
                page_idx = 0
            if page_idx < 0 or page_idx >= len(pages):
                page_idx = 0
            page = pages[page_idx]
            lines = [f"#{num} → {suit}" for num, suit in page]
            body = "\n".join(lines)
            nav = f"\nPage {page_idx+1}/{len(pages)} — /showimport <page>" if len(pages) > 1 else ""
            await event.respond(
                f"📋 **Données importées ({len(data)} numéros)**\n\n"
                f"```\n{body}\n```{nav}"
            )

        # ── Prochaine prédiction ──
        elif cmd in ('/next', '/prochaine'):
            if not bot_state['imported_data']:
                await event.respond("📭 Aucune donnée importée. Utilisez /import d'abord.")
                return
            info = get_next_prediction_info()
            last_src = bot_state['last_source_number']
            current_pred = verification_state['predicted_number']

            lines = []
            if current_pred is not None:
                cur_suit = bot_state['imported_data'].get(current_pred, '?')
                lines.append(f"🔮 **En cours:** #{current_pred} {cur_suit}")
                lines.append(f"   Déclencheur: #{current_pred - 2} | Source actuelle: #{last_src}")
                lines.append("")

            if info:
                target_num, suit, trigger = info
                lines.append(f"⏭️ **Prochaine prédiction:** #{target_num} {suit}")
                lines.append(f"   Déclencheur: #{trigger} _(attente que la source atteigne #{trigger})_")
            else:
                lines.append("✅ Toutes les prédictions disponibles ont été couvertes.")
                lines.append("Importez de nouvelles données via /import.")

            await event.respond("\n".join(lines))

        # ── Redirection canal ──
        elif cmd == '/setchannel':
            if len(parts) < 2:
                await event.respond(
                    f"📋 Usage: `/setchannel <channel_id>`\n"
                    f"Ex: `/setchannel -1001234567890`\n\n"
                    f"Canal actuel: `{active_prediction_channel}`\n"
                    f"Canal par défaut: `{PREDICTION_CHANNEL_ID}`"
                )
                return
            try:
                new_channel = int(parts[1])
                old = active_prediction_channel
                active_prediction_channel = new_channel
                if verification_state['channel_id'] is not None:
                    verification_state['channel_id'] = new_channel
                await event.respond(
                    f"✅ **Canal modifié!**\n\n"
                    f"📤 Ancien: `{old}`\n"
                    f"📥 Nouveau: `{new_channel}`"
                )
                logger.info(f"Canal: {old} → {new_channel}")
            except ValueError:
                await event.respond("❌ ID invalide. Ex: `-1001234567890`")

        elif cmd == '/resetchannel':
            active_prediction_channel = PREDICTION_CHANNEL_ID
            await event.respond(f"✅ Canal réinitialisé: `{PREDICTION_CHANNEL_ID}`")

        # ── Vérifications configurables ──
        elif cmd == '/setchecks':
            if len(parts) < 2:
                win_str = " ".join(WIN_EMOJIS[:MAX_CHECKS])
                await event.respond(
                    f"📋 Usage: `/setchecks <nombre>`  (1 à 10)\n\n"
                    f"Actuel: **{MAX_CHECKS}** vérification(s)\n"
                    f"Vérifie: N à N+{MAX_CHECKS-1}\n"
                    f"Statuts: {win_str}\n\n"
                    f"• `/setchecks 1` → seulement N, sinon PERDU\n"
                    f"• `/setchecks 4` → N, N+1, N+2, N+3 (défaut)"
                )
                return
            try:
                n = int(parts[1])
                if n < 1 or n > 10:
                    await event.respond("❌ Valeur invalide (1-10)")
                    return
                old = MAX_CHECKS
                MAX_CHECKS = n
                await event.respond(
                    f"✅ **Vérifications: {old} → {n}**\n"
                    f"Vérifie: N à N+{n-1}\n"
                    f"Statuts: {' '.join(WIN_EMOJIS[:n])}"
                )
            except ValueError:
                await event.respond("❌ Entrez un entier (1-10)")

        # ── Format des messages ──
        elif cmd == '/setformat':
            admin_dialog_state = {'step': 'format'}
            lines = []
            for i in range(1, 6):
                preview = format_preview_for_display(i, current_language)
                lines.append(f"**Format {i} — {FORMAT_NAMES[i][current_language]}:**\n```\n{preview}\n```")
            await event.respond(
                f"🎨 **Choisissez un format (1-5)**\n"
                f"(Langue: {LANGUAGES[current_language]})\n\n"
                + "\n\n".join(lines)
                + "\n\n✏️ Répondez avec le numéro (1-5):"
            )

        # ── Arrêt temporaire ──
        elif cmd == '/stop':
            if len(parts) < 2:
                await event.respond("📋 Usage: `/stop <minutes>` (5-120)")
                return
            try:
                minutes = int(parts[1])
                if minutes < 5 or minutes > 120:
                    await event.respond("❌ Durée invalide (5-120 minutes)")
                    return
                success = await start_temporary_stop(minutes)
                if success:
                    await event.respond(f"✅ Arrêt temporaire démarré: {minutes} min")
            except Exception as e:
                await event.respond(f"❌ Erreur: {e}")

        elif cmd == '/stopnow':
            if not bot_state['is_stopped']:
                await event.respond("❌ Aucun arrêt temporaire en cours")
                return
            await stop_temporary_stop()
            await event.respond("✅ Arrêt temporaire terminé")

        # ── Status ──
        elif cmd == '/status':
            current_pred = verification_state['predicted_number']
            imported_count = len(bot_state['imported_data'])
            msg = (
                f"📊 **ÉTAT DU SYSTÈME**\n\n"
                f"🔒 **Verrou:** {'🔴 OCCUPÉ' if current_pred else '🟢 LIBRE'}\n"
            )
            if current_pred:
                msg += (
                    f"   └ Prédiction #{current_pred}\n"
                    f"   └ Check: {verification_state['current_check']}/{MAX_CHECKS-1}\n"
                    f"   └ Attend: #{current_pred + verification_state['current_check']}\n"
                    f"   └ Suit: {verification_state['predicted_suit']}\n"
                )
            msg += (
                f"\n📂 **Données importées:** {imported_count} numéros\n"
                f"🎯 **Dernier source:** #{bot_state['last_source_number']}\n"
                f"🔍 **Vérifications:** {MAX_CHECKS} (N à N+{MAX_CHECKS-1})\n"
                f"🎨 **Format:** {current_format} | 🌐 **Langue:** {LANGUAGES[current_language]}\n"
                f"📡 **Canal:** `{active_prediction_channel}`\n"
                f"🛑 **Arrêt:** {'🔴 OUI' if bot_state['is_stopped'] else '🟢 NON'}"
            )
            await event.respond(msg)

        elif cmd == '/info':
            current_pred = verification_state['predicted_number']
            imported_count = len(bot_state['imported_data'])
            status_str = "🛑 ARRÊT TEMPORAIRE" if bot_state['is_stopped'] else "▶️ ACTIF"
            verif_info = "Aucune"
            if current_pred:
                next_check = current_pred + verification_state['current_check']
                remaining_timeout = PREDICTION_TIMEOUT - (bot_state['last_source_number'] - current_pred)
                verif_info = (
                    f"#{current_pred} "
                    f"(check {verification_state['current_check']}/{MAX_CHECKS-1}, "
                    f"#{next_check}, timeout {remaining_timeout})"
                )
            # Quelques exemples de la base importée
            sample = list(sorted(bot_state['imported_data'].items()))[:6]
            sample_str = " | ".join([f"#{n}→{s}" for n, s in sample]) if sample else "Aucune donnée"
            msg = (
                f"📊 **INFO COMPLÈTE**\n\n"
                f"🟢 **État:** {status_str}\n"
                f"🎯 **Source:** #{bot_state['last_source_number']}\n"
                f"🔍 **Prédiction:** #{bot_state['last_prediction_number'] or 'Aucune'}\n"
                f"🔎 **Vérification:** {verif_info}\n\n"
                f"📂 **Import:** {imported_count} numéros\n"
                f"📝 **Début de liste:** {sample_str}\n\n"
                f"🔍 **Vérifications:** {MAX_CHECKS} (N à N+{MAX_CHECKS-1})\n"
                f"🎨 **Format:** {current_format} ({FORMAT_NAMES[current_format][current_language]})\n"
                f"🌐 **Langue:** {LANGUAGES[current_language]}\n"
                f"📡 **Canal:** `{active_prediction_channel}`\n\n"
                f"💡 `/reset` ou `/forceunlock` si bloqué\n"
                f"🔄 Reset auto au numéro #1440"
            )
            await event.respond(msg)

        elif cmd == '/reset':
            old_pred = verification_state['predicted_number']
            do_bot_reset()
            msg = "🔄 RESET complet!"
            if old_pred:
                msg += f" (prédiction #{old_pred} effacée)"
            msg += " Système libéré!"
            await event.respond(msg)

        elif cmd == '/forceunlock':
            old_pred = verification_state['predicted_number']
            reset_verification_state()
            await event.respond(f"🔓 FORCÉ! #{old_pred} annulée. Système libre!")

        elif cmd == '/bilan':
            if stats_bilan['total'] == 0:
                await event.respond("📊 Aucune prédiction pour l'instant.")
                return
            win_rate = (stats_bilan['wins'] / stats_bilan['total']) * 100
            win_lines = ""
            for emoji, count in sorted(stats_bilan['win_details'].items()):
                idx = WIN_EMOJIS.index(emoji) if emoji in WIN_EMOJIS else '?'
                win_lines += f"  • N+{idx}: {count}\n"
            if not win_lines:
                win_lines = "  • Aucun\n"
            await event.respond(
                f"📊 **BILAN**\n\n"
                f"🎯 Total: {stats_bilan['total']}\n"
                f"✅ Victoires: {stats_bilan['wins']} ({win_rate:.1f}%)\n"
                f"❌ Défaites: {stats_bilan['losses']}\n\n"
                f"**Détails victoires:**\n{win_lines}"
                f"🔍 Config: {MAX_CHECKS} vérification(s)"
            )

        else:
            await event.respond("❓ Commande inconnue. /start pour la liste.")

    except Exception as e:
        logger.error(f"Erreur commande: {e}")
        await event.respond(f"❌ Erreur: {str(e)}")

# ============================================================
# IMPORT INLINE (texte direct) + UPLOAD DE FICHIER
# ============================================================

async def apply_import_results(event, pairs, errors, source_label, mode='replace'):
    """
    Applique les paires parsées à la base et envoie le rapport.
    mode='replace' : efface l'ancien et remplace par le nouveau
    mode='merge'   : fusionne ancien+nouveau (le nouveau l'emporte sur les doublons)
    """
    global admin_dialog_state
    if not pairs and not errors:
        await event.respond("❌ Aucune paire trouvée. Vérifiez le format.")
        admin_dialog_state = {}
        return

    conflicts = {}   # {num: (old_suit, new_suit)}
    added = 0
    skipped = 0

    if mode == 'replace':
        bot_state['imported_data'] = {}
        for number, suit in pairs.items():
            if number in EXCLUDED_NUMBERS:
                skipped += 1
                continue
            bot_state['imported_data'][number] = suit
            added += 1
    else:
        # Fusion : le nouveau l'emporte sur les doublons
        for number, suit in pairs.items():
            if number in EXCLUDED_NUMBERS:
                skipped += 1
                continue
            if number in bot_state['imported_data']:
                old = bot_state['imported_data'][number]
                if old != suit:
                    conflicts[number] = (old, suit)
            bot_state['imported_data'][number] = suit
            added += 1

    # Trier le stock par numéro
    bot_state['imported_data'] = dict(sorted(bot_state['imported_data'].items()))

    admin_dialog_state = {}

    # Sauvegarder sur disque
    save_imported_data()

    mode_label = "🔄 Remplacement" if mode == 'replace' else "➕ Fusion"
    summary = (
        f"✅ **Import {source_label} — {mode_label} terminé!**\n\n"
        f"📊 **Résultats:**\n"
        f"  • ✅ Numéros importés: {added}\n"
        f"  • ⏭️ Exclus ignorés: {skipped}\n"
        f"  • ❌ Lignes invalides: {len(errors)}\n"
        f"  • 📦 Stock total: {len(bot_state['imported_data'])} numéros\n"
    )
    if mode == 'merge' and conflicts:
        conf_lines = "\n".join([f"  #{n}: {old} → {new}" for n, (old, new) in list(conflicts.items())[:10]])
        if len(conflicts) > 10:
            conf_lines += f"\n  ... et {len(conflicts)-10} autres"
        summary += f"\n⚠️ **Doublons mis à jour ({len(conflicts)}):**\n```\n{conf_lines}\n```"
    if errors:
        preview = "\n".join(errors[:6])
        if len(errors) > 6:
            preview += f"\n... et {len(errors)-6} autres"
        summary += f"\n\n**Erreurs de format:**\n```\n{preview}\n```"
    if pairs:
        sample = list(sorted(pairs.items()))[:5]
        sample_str = "\n".join([f"  #{n} → {s}" for n, s in sample])
        if len(pairs) > 5:
            sample_str += f"\n  ... et {len(pairs)-5} autres"
        summary += f"\n\n**Extrait importé:**\n```\n{sample_str}\n```"
        summary += f"\n\n📋 /showimport pour voir toute la liste | /next pour la prochaine prédiction"

    await event.respond(summary)
    logger.info(f"Import {source_label} ({mode}): {added} ajoutés, {skipped} exclus, {len(conflicts)} conflits, {len(errors)} erreurs")


async def process_inline_import(event, text):
    """Traite un message texte direct envoyé par l'admin comme données d'import."""
    mode = admin_dialog_state.get('mode', 'replace')
    await event.respond("⏳ Traitement du texte...")
    pairs, errors = parse_number_suit_text(text)
    await apply_import_results(event, pairs, errors, "message direct", mode=mode)


async def handle_admin_file(event):
    global admin_dialog_state
    if event.sender_id != ADMIN_ID:
        return
    if admin_dialog_state.get('step') != 'waiting_file':
        return

    msg = event.message
    if not msg.document:
        await event.respond("❌ Envoyez un fichier .txt ou .pdf. /cancel pour annuler.")
        return

    filename = ''
    if msg.document.attributes:
        for attr in msg.document.attributes:
            if hasattr(attr, 'file_name'):
                filename = attr.file_name.lower()
                break

    if not (filename.endswith('.txt') or filename.endswith('.pdf')):
        await event.respond(
            f"❌ Format non supporté: `{filename}`\n"
            "Seuls .txt et .pdf sont acceptés. /cancel pour annuler."
        )
        return

    ext = "PDF" if filename.endswith('.pdf') else "TXT"
    mode = admin_dialog_state.get('mode', 'replace')
    await event.respond(f"⏳ Traitement du fichier {ext}...")

    try:
        file_bytes = await bot_client.download_media(msg, bytes)
        if filename.endswith('.pdf'):
            pairs, errors = parse_number_suit_pdf(file_bytes)
        else:
            text_content = file_bytes.decode('utf-8', errors='replace')
            pairs, errors = parse_number_suit_text(text_content)
        await apply_import_results(event, pairs, errors, f"fichier {ext}", mode=mode)
    except Exception as e:
        logger.error(f"Erreur import fichier: {e}")
        await event.respond(f"❌ Erreur: {str(e)}")
        admin_dialog_state = {}

# ============================================================
# DÉMARRAGE
# ============================================================

async def start_bot():
    global bot_client

    session = os.getenv('TELEGRAM_SESSION', '')
    bot_client = TelegramClient(StringSession(session), API_ID, API_HASH)

    try:
        await bot_client.start(bot_token=BOT_TOKEN)
        logger.info("✅ Bot connecté")

        @bot_client.on(events.NewMessage(chats=SOURCE_CHANNEL_ID))
        async def source_handler(event):
            await process_source_message(event, is_edit=False)

        @bot_client.on(events.MessageEdited(chats=SOURCE_CHANNEL_ID))
        async def edit_handler(event):
            await process_source_message(event, is_edit=True)

        @bot_client.on(events.NewMessage(func=lambda e: e.sender_id == ADMIN_ID))
        async def admin_handler(event):
            msg = event.message
            if msg.document and admin_dialog_state.get('step') == 'waiting_file':
                await handle_admin_file(event)
                return
            if msg.text:
                await handle_admin_commands(event)

        # Lancer les phrases horaires en tâche de fond
        bot_state['phrase_task'] = asyncio.create_task(send_hourly_phrases())

        startup = (
            f"🤖 **BOT PRÉDICTION v10.0 DÉMARRÉ**\n\n"
            f"📂 **Données importées:** {len(bot_state['imported_data'])} numéros\n"
            f"🔍 **Vérifications:** {MAX_CHECKS} (N à N+{MAX_CHECKS-1})\n"
            f"🎨 **Format:** {current_format} | 🌐 **Langue:** {LANGUAGES[current_language]}\n"
            f"📡 **Canal:** {active_prediction_channel}\n"
            f"💬 **Phrases:** 20 phrases, envoi toutes les heures\n\n"
            f"✨ **v10.0:**\n"
            f"• Prédictions sur données importées uniquement\n"
            f"• Reset automatique au numéro #1440\n"
            f"• Phrases de sagesse horaires\n"
            f"• Suppression des systèmes de pause et de cycle\n\n"
            f"⚠️ Importez d'abord votre liste via /import\n"
            f"/start pour les commandes"
        )

        await bot_client.send_message(ADMIN_ID, startup)
        return bot_client

    except Exception as e:
        logger.error(f"Erreur démarrage: {e}")
        return None


async def main():
    logger.info("🚀 Démarrage v10.0...")
    web_runner = await start_web_server()
    client = await start_bot()
    if not client:
        return
    logger.info("✅ Bot opérationnel")
    try:
        while True:
            if bot_state['is_stopped']:
                if bot_state['stop_end'] and datetime.now() >= bot_state['stop_end']:
                    logger.info("⏰ Fin de l'arrêt temporaire")
                    await stop_temporary_stop()
            await asyncio.sleep(30)
    except KeyboardInterrupt:
        logger.info("👋 Arrêt")
    finally:
        if bot_state['phrase_task']:
            bot_state['phrase_task'].cancel()
        await client.disconnect()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
    except Exception as e:
        logger.error(f"Fatal: {e}")
        sys.exit(1)
