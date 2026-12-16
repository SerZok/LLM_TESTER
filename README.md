# DCMF

Стенд сравнивает восемь способов генерации входов для 20 программ C++17. Исследуемый фактор — представление мутационной обратной связи в контексте локальной LLM. Ожидаемые ответы вычисляют Python-оракулы. Гипотеза о преимуществе S3 проверяется сравнением с S2.

## Установка

Из корня репозитория в Linux с Python 3.11+, Docker Engine и Ollama выполните следующие команды.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[test]"
docker pull gcc:13
ollama pull qwen2.5-coder:1.5b
python -m dcmf doctor
python -m dcmf validate
python -m pytest -q
```

Если служба Ollama ещё не запущена, до загрузки модели выполните `ollama serve` в отдельном терминале. Проверьте `ollama list` и `docker info`. Команда doctor показывает доступность утилит в PATH. Команда validate проверяет структуру эталонных задач. Реальная компиляция происходит при запуске эксперимента.

## Windows и Docker Desktop

Включите Linux containers в Docker Desktop и запустите Ollama для Windows. Из корня репозитория в PowerShell выполните подготовку и быструю проверку. Профили с суффиксом -local предназначены для отдельного Linux-окружения.

```powershell
$env:PYTHONUTF8 = "1"
docker info --format '{{.OSType}}'
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
docker pull gcc:13
ollama pull qwen2.5-coder:1.5b
.\.venv\Scripts\python.exe -m dcmf validate
.\.venv\Scripts\python.exe -m dcmf experiment --config configs/quick.yaml
```

Первая команда Docker должна показать linux. Для включения проверок компиляции и закрытых примеров задайте `$env:DCMF_DOCKER_CONFIG = "configs/smoke.yaml"` и выполните `.\.venv\Scripts\python.exe -m pytest -q`. Запуски на Windows в этом репозитории не проверялись.

## Новые профили S0–S7

|Конфигурация|Программы|Повторы|Лимиты предложений|Испытания|
|---|---:|---:|---|---:|
|configs/quick.yaml|2|1|3|16|
|configs/main.yaml|20|3|8|480|
|configs/extended.yaml|20|10|4, 8, 16|4800|

Выберите одну из команд. Для первого знакомства достаточно Quick. При использовании PowerShell замените python на `.\.venv\Scripts\python.exe`.

```bash
python -m dcmf experiment --config configs/quick.yaml
python -m dcmf experiment --config configs/main.yaml
python -m dcmf experiment --config configs/extended.yaml
```

S5 случайно выбирает допустимые входы по seed, S6 возвращает модели результаты предыдущих проверок, S7 сначала ищет границы и тратит остаток бюджета на DCMF. Команда `python -m dcmf mutate shipping_cost --extended` показывает полный набор мутантов задачи. Подробности и критерии сложности приведены в [описании протокола](docs/protocol-v2.md).

В каталоге запуска откройте report.md. Расчёты по повторам находятся в metrics, по программам в summary, средний и общий MS в overall. Данные записаны в CSV и JSON, графики в figures. Новый отчёт автоматически включает сравнения S3/S6 и S4/S7. Проверка сохранённого запуска не требует Ollama.

## Исходный протокол S0–S4



```bash
python -m dcmf mutate threshold
python -m dcmf experiment --config configs/smoke.yaml
python -m dcmf experiment --config configs/pilot.yaml
```

Smoke проверяет Threshold за один повтор. Pilot охватывает пять программ, три повтора, пять стратегий и четыре позиции для входов на стратегию за повтор. Для расширенного бюджета предусмотрен `configs/experiment.yaml`. Файл default.yaml служит примером. Каждый конфигурационный файл читается самостоятельно, недостающие поля берутся из моделей в config.py.

Обычный профиль требует Docker с cgroups. Для воспроизведения профиля этой работы на Debian 13 amd64 с g++-14 и Docker без cgroups соберите компактный образ из системных файлов и используйте отдельные конфигурации.

```bash
bash scripts/local-gcc-image.sh
python -m dcmf experiment --config configs/smoke-local.yaml
python -m dcmf experiment --config configs/pilot-local.yaml
```

В этом профиле остаются ограничения времени, адресного пространства каждого процесса и числа процессов пользователя. Общие лимиты CPU и памяти контейнера средствами cgroups не включены. Запуск C++ на хосте отключён. Без модели можно создать копию YAML с `strategies: [S4]` для отдельной технической проверки.

## Работа с результатами

CLI печатает путь к каталогу запуска. Для готового сравнительного запуска можно заново построить графики и сверить метрики с журналами. Подставьте имя каталога в переменную RUN.

```bash
RUN=results/ИМЯ_КАТАЛОГА
python -m dcmf report --run "$RUN"
python scripts/audit.py "$RUN"
```

Для продолжения прерванного запуска используйте `python -m dcmf experiment --config "$RUN/config.yaml" --resume "$RUN"`. Требуются прежние исходники, конфигурация, модель и образ. Восстановление обрезает незавершённую часть журналов до последней сохранённой строки метрик и повторяет прерванную стратегию.

- [Данные и графики быстрой проверки S0–S7](results/20261216T211143700386Z_quick/report.md)
- [Методика и метрики](docs/methodology.md)
- [Архитектура](docs/architecture.md)
- [Как работает DCMF — девять диаграмм PlantUML](docs/diagrams/README.md)
- [Алгоритм DCMF](docs/differential_context.md)
- [Ограничения](docs/limitations.md)
- [Фактические результаты](docs/experiment_results.md)
- [Статус](STATUS.md)

Для дополнительной проверки реальной компиляции, передачи stdin, изоляции сети, таймаута и статусов ошибок задайте профиль при запуске тестов.

```bash
DCMF_DOCKER_CONFIG=configs/smoke.yaml python -m pytest -q
```

Только для исторического профиля Pilot команда `python scripts/compare.py "$RUN"` проверяет журналы и записывает comparison.csv с объединёнными показателями, а также pairs.csv с попарными разностями по программе и повтору.
