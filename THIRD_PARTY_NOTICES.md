# Сторонние компоненты и лицензии

Состав исходников и рецептов сборки форка [shevchenko-dl/1c-mcp-toolkit](https://github.com/shevchenko-dl/1c-mcp-toolkit) на 01.01.2027. Основа — [ROCTUP/1c-mcp-toolkit 1.10.0](https://github.com/ROCTUP/1c-mcp-toolkit/tree/ca14a987fa642c8268f77ff2b1ea78716658b1c8). См. [GNU GPL v3](LICENSE) и [реестр изменений](IMPROVEMENTS.md). За отдельными компонентами сохраняются их уведомления и условия.

## Код в репозитории

| Компонент | Использование | Уведомление с условиями |
| --- | --- | --- |
| [1С:JSON](https://github.com/cyberkompot/1C-JSON/blob/2792aaff1fab81a033443dfeaccc37e5aba2b62c/LICENSE) · Alexandr Pereverzev | Код на основе модуля в [основной форме](1c/MCPToolkit/MCPToolkit/Forms/Форма/Ext/Form/Module.bsl#L15062) и [настройках анонимизации](1c/MCPToolkit/MCPToolkit/Forms/ФормаНастройкиТочнойАнонимизации/Ext/Form/Module.bsl#L1963). Сохранять уведомление и при переносе кода в сгенерированные модули. Точная исходная редакция не установлена | [MIT](LICENSES/1C-JSON.txt) |
| [ctoon](native_components/ToonConverter/third_party/ctoon) · Mohammad Raziei | ToonConverter. [Архивная C++-версия](https://github.com/MohammadRaziei/ctoon/blob/e50982332cbc8aa5a6d71dabde12306cd2171ba6/README.md#L202) указывает MIT. [Текст автора](https://github.com/MohammadRaziei/ctoon/blob/2bac32a9b3337596a2084e36f006754ec9b1f105/LICENSE) добавлен позднее. Встроенная копия отличается от архива, её точная ревизия требует подтверждения | [MIT](LICENSES/ctoon.txt) |
| ordered-map · Thibaut Goetghebuer-Planchon | [ordered_hash.h](native_components/ToonConverter/third_party/ctoon/includes/ordered_hash.h) и [ordered_map.h](native_components/ToonConverter/third_party/ctoon/includes/ordered_map.h) в ctoon | [MIT](LICENSES/ordered-map.txt) |
| yyjson · YaoYuan | [yyjson.c](native_components/ToonConverter/third_party/ctoon/src/sources/yyjson.c) и [yyjson.h](native_components/ToonConverter/third_party/ctoon/src/sources/yyjson.h) в ctoon | [MIT](LICENSES/yyjson.txt) |
| [nlohmann/json 3.12.0](https://github.com/nlohmann/json/blob/v3.12.0/LICENSE.MIT) · Niels Lohmann | [QueryLineageAnalyzer](native_components/QueryLineageAnalyzer/include/nlohmann/json.hpp). Вложенные фрагменты перечислены ниже | [MIT](LICENSES/nlohmann-json.txt) |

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
| [PCRE2 10.46](https://github.com/PCRE2Project/pcre2/blob/pcre2-10.46/LICENCE.md) и Zig 0.13.0 | [RegexHelper, Windows x64](native_components/RegexHelper/build_zig_win64.py). Сохранить все разделы, в том числе исключение PCRE2, уведомления MinGW, libc++, libc++abi и libunwind | [Полный комплект для этой сборки](native_components/RegexHelper/win64/THIRD_PARTY_NOTICES.txt) |

## Что проверить до выпуска

- В каталогах `native_components/*/include` шести компонент присутствуют заголовки Native API 1С. Условия их копирования, изменения и публичного распространения требуют отдельного подтверждения по исходной поставке. [Скрипт RegexHelper](native_components/RegexHelper/build_zig_win64.py#L19) изменяет временные копии ComponentBase.h и IMemoryManager.h. Настоящий перечень не устанавливает лицензию на эти файлы.
- Сопоставить каждую выпускаемую EPF и вложенную библиотеку с исходниками, версиями зависимостей и сценариями сборки. Обеспечить доступ к соответствующим исходникам. В комплект уведомлений включить LICENSE, этот файл, каталог LICENSES и указанные выше уведомления RegexHelper при поставке его сборки Windows x64.
- Каталог build содержит унаследованные EPF. Их фактический состав, другие платформы и готовые образы по [Dockerfile](Dockerfile), включая пакеты ОС, Python и модель, требуют проверки по конкретным артефактам.
