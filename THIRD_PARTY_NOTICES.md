# Сторонние компоненты и лицензии

Состав исходников и рецептов сборки форка [shevchenko-dl/1c-mcp-toolkit](https://github.com/shevchenko-dl/1c-mcp-toolkit) на 01.01.2027. Основа — [ROCTUP/1c-mcp-toolkit 1.10.0](https://github.com/ROCTUP/1c-mcp-toolkit/tree/ca14a987fa642c8268f77ff2b1ea78716658b1c8). См. [GNU GPL v3](LICENSE) и [реестр изменений](IMPROVEMENTS.md). За отдельными компонентами сохраняются их уведомления и условия.

## Код в репозитории

| Компонент | Использование | Уведомление с условиями |
| --- | --- | --- |
| [1С:JSON](https://github.com/cyberkompot/1C-JSON/tree/2792aaff1fab81a033443dfeaccc37e5aba2b62c) · Alexandr Pereverzev | Четыре адаптированных модуля BSL. В каждом сохранено русское уведомление из исходного модуля. См. сопоставление ниже | [MIT](LICENSES/1C-JSON.txt) |
| [ctoon](native_components/ToonConverter/third_party/ctoon) · Mohammad Raziei и участники, в том числе Bartel Van Nieuwenhuyse | ToonConverter. [Условия C++-редакции](https://github.com/MohammadRaziei/ctoon/blob/0edd2297f31e005243ec97a118026ba9702b8c01/README.md#L303) и [позднее опубликованный текст правообладателя](https://github.com/MohammadRaziei/ctoon/blob/2bac32a9b3337596a2084e36f006754ec9b1f105/LICENSE) | [MIT](LICENSES/ctoon.txt) |
| ordered-map · Thibaut Goetghebuer-Planchon | [ordered_hash.h](native_components/ToonConverter/third_party/ctoon/includes/ordered_hash.h) и [ordered_map.h](native_components/ToonConverter/third_party/ctoon/includes/ordered_map.h) в ctoon | [MIT](LICENSES/ordered-map.txt) |
| yyjson · YaoYuan | [yyjson.c](native_components/ToonConverter/third_party/ctoon/src/sources/yyjson.c) и [yyjson.h](native_components/ToonConverter/third_party/ctoon/src/sources/yyjson.h) в ctoon | [MIT](LICENSES/yyjson.txt) |
| [nlohmann/json 3.12.0](https://github.com/nlohmann/json/blob/v3.12.0/LICENSE.MIT) · Niels Lohmann | [QueryLineageAnalyzer](native_components/QueryLineageAnalyzer/include/nlohmann/json.hpp). Вложенные фрагменты перечислены ниже | [MIT](LICENSES/nlohmann-json.txt) |

### Происхождение адаптаций

**1С:JSON.** Сопоставление выполнено с [редакцией 2.0.0.18](https://github.com/cyberkompot/1C-JSON/blob/2792aaff1fab81a033443dfeaccc37e5aba2b62c/README.md). Совпадают имена и части реализации процедур и функций. Условия MIT в CF и EPF для 8.1–8.3 одинаковы. В вариантах 8.1 указано Copyright © 2010-2013 Александр Переверзев. В вариантах 8.2 и 8.3 указано Copyright © 2010-2019 Александр Переверзев. Восстановлены заголовки 8.2 и 8.3. Точная точка заимствования неизвестна. Переносите уведомления вместе с адаптациями.

- [Модуль объекта Toolkit](1c/MCPToolkit/MCPToolkit/Ext/ObjectModule.bsl)
- [Основная форма](1c/MCPToolkit/MCPToolkit/Forms/Форма/Ext/Form/Module.bsl)
- [Форма настроек анонимизации](1c/MCPToolkit/MCPToolkit/Forms/ФормаНастройкиТочнойАнонимизации/Ext/Form/Module.bsl)
- [Форма Launcher](1c/MCPToolkitLauncher/MCPToolkitLauncher/Forms/Форма/Ext/Form/Module.bsl)

**ctoon.** Девять из десяти файлов [первого импорта в Toolkit 1.2](https://github.com/ROCTUP/1c-mcp-toolkit/commit/5c32e444088d37e55c07d4d5227921e370b7d3b0) от 25.02.2026 совпадают побайтно с [редакцией C++ от 18.01.2026](https://github.com/MohammadRaziei/ctoon/tree/0edd2297f31e005243ec97a118026ba9702b8c01). В ordered_map.h на строке 79 изменён контейнер по умолчанию с std::deque на std::vector. Затем [Toolkit 1.7.0](https://github.com/ROCTUP/1c-mcp-toolkit/commit/3df4e82cd66db1022fe76d766f666fdbaf65ef82) от 29.04.2026 изменил ctoon.h, ctoon.cpp и ctoon_json.cpp. Эти десять файлов поставляются в редакции Toolkit с теми же уведомлениями об авторстве. Включённый позднее текст MIT дополняет указание лицензии в README сопоставленной редакции.

### Дополнительные уведомления для json.hpp

См. [сведения об авторстве в nlohmann/json](https://github.com/nlohmann/json/blob/v3.12.0/docs/mkdocs/docs/home/license.md) и комментарии в самом заголовке. Разрешение и отказ от гарантий в [тексте MIT](LICENSES/nlohmann-json.txt) также относятся к первым двум фрагментам с указанным здесь авторством.

- Декодер UTF-8. Copyright (c) 2008-2009 Björn Hoehrmann <bjoern@hoehrmann.de>. MIT.
- Адаптация Grisu2. Copyright (c) 2009 Florian Loitsch. MIT.
- Hedley. Copyright (c) 2016-2021 Evan Nemerson <evan@nemerson.com>. [CC0 1.0](LICENSES/Hedley-CC0-1.0.txt), [текст SPDX](https://github.com/spdx/license-list-data/blob/main/text/CC0-1.0.txt).
- Фрагмент [Abseil utility.h](https://github.com/abseil/abseil-cpp/blob/10cb35e459f5ecca5b2ff107635da0bfa41011b4/absl/utility/utility.h). Copyright 2018 The Abseil Authors. [Apache License 2.0](LICENSES/Abseil-Apache-2.0.txt), [оригинал](https://github.com/abseil/abseil-cpp/blob/10cb35e459f5ecca5b2ff107635da0bfa41011b4/LICENSE).

## Зависимости сборки

| Библиотека | Компонент и способ подключения | Уведомление с условиями |
| --- | --- | --- |
| [cpp-httplib v0.18.3](https://github.com/yhirose/cpp-httplib/blob/v0.18.3/LICENSE) · yhirose | [MCPHttpTransport](native_components/MCPHttpTransport/CMakeLists.txt) загружает заголовок при его отсутствии и исправляет обработку ошибки отправки HTTP-заголовков | [MIT](LICENSES/cpp-httplib.txt) |
| [miniz 3.1.1](https://github.com/richgel999/miniz/blob/3.1.1/LICENSE) | [ScreenCapture](native_components/ScreenCapture/CMakeLists.txt) и [SyntaxHelpReader](native_components/SyntaxHelpReader/CMakeLists.txt) загружают архив для сборки | [MIT](LICENSES/miniz.txt) |
| [PCRE2 10.46](https://github.com/PCRE2Project/pcre2/blob/pcre2-10.46/LICENCE.md) | [RegexHelper, Windows x64](native_components/RegexHelper/win64/README.md). Для MSVC применяется раздел PCRE2, включая исключение. Уведомления Zig сохранены для исторической сборки | [Полный комплект для этой сборки](native_components/RegexHelper/win64/THIRD_PARTY_NOTICES.txt) |

## Условия сборки

[Инструкция для Windows](docs/build-windows.md) предусматривает получение SDK 1С отдельно. Заголовки SDK и готовые EPF исключены из этой редакции. Условия распространения бинарников требуют отдельной проверки. Сохраняйте лицензии, авторство и соответствующие исходники. При передаче образа отдельно проверьте пакеты ОС, Python и модель.
