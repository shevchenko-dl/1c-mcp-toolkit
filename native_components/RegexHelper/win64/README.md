# RegexHelper для Windows x64

[Сборка MSVC](../../../docs/build-windows.md) использует подлинные заголовки внешнего SDK и статическую PCRE2 10.46. Оба варианта обработки получают один проверенный модуль. Вызов FindMatchesPackedV1 проверяется до упаковки в десяти отдельных процессах. Для повторного запуска используйте команду из каталога сборки.

~~~powershell
ctest --test-dir native/RegexHelper --no-tests=error --output-on-failure --repeat until-fail:10
~~~

[Уведомления](THIRD_PARTY_NOTICES.txt) включают PCRE2 и исторические условия для прежней сборки Zig. В текущей сборке Windows используется MSVC. При обновлении заменяйте комплект целиком.
