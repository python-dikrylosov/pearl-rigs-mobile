<p align="center">
  <img src="assets/logo.png" alt="Pearl Rigs" width="120">
</p>

<h1 align="center">Pearl Rigs — мобильный мониторинг ригов Pearl (PRL)</h1>

<p align="center">
  Kivy-приложение для Android (и Windows — для отладки): показывает, <b>сколько ригов (воркеров) в сети</b>,
  их хешрейт, шары и баланс кошелька на пуле <b>Kryptex Pool</b> (Pearl / PRL).<br>
  Тёмная тема в стиле Pearl Miner GUI, автообновление каждые 30 секунд.
</p>

<p align="center">
  <img src="docs/screenshot.png" alt="Экран мониторинга" width="330">
  &nbsp;&nbsp;
  <img src="docs/screenshot-settings.png" alt="Настройки кошелька" width="330">
</p>

## Что показывает

- **РИГОВ ОНЛАЙН `N / M`** — крупный счётчик: сколько воркеров в сети из всех, что когда-либо были на пуле с этим кошельком.
- **Суммарный хешрейт** онлайн-ригов (средний за 30 минут).
- **Карточки ригов**: имя воркера, статус `В СЕТИ` / `ОФФЛАЙН`, хешрейт за 30 мин / 3 ч / 24 ч, принятые / старые / битые шары, версия майнера (например `OneZeroMiner/1.8.7`), страна, время последнего шара.
- **Баланс пула**: всего PRL, подтверждено, в созревании, полоса прогресса до выплаты и порог выплаты.
- **Автообновление** раз в 30 с + кнопка «Обновить»; на Android — обновление при возврате в приложение.
- **Настройки**: достаточно один раз указать **публичный адрес кошелька** (`prl1…`). Он хранится только на устройстве (в папке приложения), никуда не отправляется и не требует приватных ключей.

> Приложение только **смотрит** статистику через публичный API пула. Оно не майнит, не управляет майнером и не имеет доступа к средствам.

## Откуда данные

Публичный API Kryptex Pool (документация: <https://pool.kryptex.com/api>, спецификация `openapi.yaml`):

| Что | Запрос |
|---|---|
| Воркеры (риги) | `GET https://pool.kryptex.com/prl/api/v3/miner/workers/{wallet}` |
| Баланс | `GET https://pool.kryptex.com/prl/api/v1/miner/balance/{wallet}` |

## Запуск на ПК (Windows / macOS / Linux) — для отладки

```powershell
python -m venv .venv
.venv\Scripts\pip install kivy certifi
.venv\Scripts\python main.py
```

Окно `430x900` (как экран телефона). Кошелёк вводится в приложении (кнопка «кошелёк…» → «Настройки»).
Для отладки можно задать окружение: `PEARL_RIGS_WALLET` (кошелёк) и `PEARL_RIGS_CONFIG` (путь к config.json).

## Сборка APK (Linux / виртуальная машина)

Нужны: Linux x86_64, Python 3.10+, JDK 17, ~15–20 ГБ свободного места и интернет (первая сборка скачивает Android SDK/NDK).

```bash
sudo apt-get update
sudo apt-get install -y git zip unzip autoconf libtool pkg-config zlib1g-dev \
    libncurses5-dev libncursesw5-dev cmake libffi-dev libssl-dev automake \
    openjdk-17-jdk-headless

python3 -m venv .venv-builder && source .venv-builder/bin/activate
pip install --upgrade pip
pip install buildozer "cython<3"

# в папке репозитория:
buildozer android debug
```

Готовый APK появится в `bin/`: `bin/pearlrigs-1.0.0-arm64-v8a-debug.apk` (debug-подпись, ставится на телефон с разрешённой установкой из неизвестных источников).

Параметры сборки — в `buildozer.spec`:

- `requirements = python3,kivy,certifi` (`certifi` — корневые сертификаты, чтобы HTTPS работал на Android);
- `android.permissions = INTERNET` — других разрешений не нужно;
- `android.api = 34`, `android.minapi = 24` (Android 7.0+), `android.ndk = 25b`;
- `android.archs = arm64-v8a` (64-битные телефоны; для старых 32-битных добавить `armeabi-v7a`, но сборка будет дольше);
- `orientation = portrait`, `fullscreen = 0`.

## Структура

```
main.py            — всё приложение (Kivy): интерфейс, API-клиент, хранение кошелька
assets/logo.png    — логотип в шапке
assets/icon.png    — иконка приложения (256×256)
buildozer.spec     — конфигурация сборки APK
docs/              — скриншоты для README
```

## Скриншоты

- `docs/screenshot.png` — основной экран (снят на Windows с реальными данными пула).
- `docs/screenshot-settings.png` — окно ввода кошелька.

## Лицензия

MIT — см. [LICENSE](LICENSE).
