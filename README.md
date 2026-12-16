# DCMF

Стенд сравнивает пять способов генерации входов для C++17. Исследуемый фактор — представление мутационной обратной связи в контексте локальной LLM. Ожидаемые ответы вычисляют Python-оракулы. Гипотеза о преимуществе S3 проверяется сравнением с S2.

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

## Запуск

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

- [Методика и метрики](docs/methodology.md)
- [Архитектура](docs/architecture.md)
- [Как работает DCMF — шесть диаграмм PlantUML](docs/diagrams/README.md)
- [Алгоритм DCMF](docs/differential_context.md)
- [Ограничения](docs/limitations.md)
- [Фактические результаты](docs/experiment_results.md)
- [Статус](STATUS.md)

Для дополнительной проверки реальной компиляции, передачи stdin, изоляции сети, таймаута и статусов ошибок задайте профиль при запуске тестов.

```bash
DCMF_DOCKER_CONFIG=configs/smoke.yaml python -m pytest -q
```

Для готового Pilot команда `python scripts/compare.py "$RUN"` проверяет журналы и записывает comparison.csv с объединёнными показателями, а также pairs.csv с попарными разностями по программе и повтору.
