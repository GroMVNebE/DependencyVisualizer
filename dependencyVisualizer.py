import argparse
import configparser
import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional
from collections import deque


class ConfigError(Exception):
    """Кастомное исключение для ошибок конфигурации"""
    pass


class DependencyAnalyzerConfig:
    """Класс для работы с конфигурацией анализатора зависимостей"""

    def __init__(self, config_path: str = "config.ini"):
        self.config_path = config_path
        self.config = configparser.ConfigParser()
        self.default_config = {
            'analyzer': {
                'package_name': 'requests',
                'repository_url': 'https://pypi.org/simple/',
                'work_mode': 'remote',
                'output_format': 'tree',
                'max_depth': '3'
            }
        }

    def load_config(self) -> Dict[str, Any]:
        """Загрузка конфигурации из файла"""
        if not os.path.exists(self.config_path):
            raise ConfigError(
                f"Конфигурационный файл '{self.config_path}' не найден")

        try:
            self.config.read(self.config_path, encoding='utf-8')

            if 'analyzer' not in self.config:
                raise ConfigError(
                    "Секция 'analyzer' не найдена в конфигурационном файле")

            return self._validate_config()

        except configparser.Error as e:
            raise ConfigError(f"Ошибка парсинга конфигурационного файла: {e}")

    def _validate_config(self) -> Dict[str, Any]:
        """Валидация параметров конфигурации"""
        analyzer_section = self.config['analyzer']

        # Проверка обязательных параметров
        required_params = ['package_name', 'repository_url', 'work_mode']
        for param in required_params:
            if param not in analyzer_section:
                raise ConfigError(
                    f"Обязательный параметр '{param}' отсутствует в конфигурации")

        config_dict = {
            'package_name': analyzer_section['package_name'],
            'repository_url': analyzer_section['repository_url'],
            'work_mode': analyzer_section['work_mode'],
            'output_format': analyzer_section.get('output_format', 'tree'),
            'max_depth': int(analyzer_section.get('max_depth', 3))
        }

        # Валидация work_mode
        valid_modes = ['remote', 'local']
        if config_dict['work_mode'] not in valid_modes:
            raise ConfigError(
                f"Недопустимый режим работы: {config_dict['work_mode']}. Допустимые значения: {valid_modes}")

        # Валидация output_format
        valid_formats = ['tree', 'list', 'json']
        if config_dict['output_format'] not in valid_formats:
            raise ConfigError(
                f"Недопустимый формат вывода: {config_dict['output_format']}. Допустимые значения: {valid_formats}")

        # Валидация max_depth
        if config_dict['max_depth'] < 1:
            raise ConfigError(
                "Максимальная глубина анализа должна быть положительным числом")

        return config_dict

    def create_default_config(self):
        """Создание конфигурационного файла с настройками по умолчанию"""
        try:
            self.config.read_dict(self.default_config)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                self.config.write(f)
            print(
                f"Создан конфигурационный файл по умолчанию: {self.config_path}")
        except Exception as e:
            raise ConfigError(f"Ошибка создания конфигурационного файла: {e}")


class DependencyAnalyzer:
    """Основной класс анализатора зависимостей"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.dependencies = {}

    def analyze_dependencies(self):
        """Анализ зависимостей пакета"""
        print(f"Анализ зависимостей для пакета: {self.config['package_name']}")
        print(f"Режим работы: {self.config['work_mode']}")
        print(f"Источник: {self.config['repository_url']}")
        print(f"Формат вывода: {self.config['output_format']}")
        print(f"Максимальная глубина: {self.config['max_depth']}")
        print("-" * 50)

        # Имитация анализа зависимостей
        # В реальном приложении здесь была бы логика получения зависимостей
        self._simulate_dependency_analysis()

        self._output_results()

    def _simulate_dependency_analysis(self):
        """Имитация анализа зависимостей для демонстрации"""
        # Примерные зависимости для демонстрации
        sample_deps = {
            'requests': ['urllib3', 'chardet', 'certifi', 'idna'],
            'urllib3': ['brotli', 'pyOpenSSL', 'cryptography'],
            'chardet': [],
            'certifi': [],
            'idna': [],
            'brotli': [],
            'pyOpenSSL': ['cryptography', 'six'],
            'cryptography': ['cffi', 'setuptools'],
            'six': [],
            'cffi': ['pycparser'],
            'setuptools': [],
            'pycparser': []
        }

        def build_deps_tree(package, depth=0, max_depth=3):
            tree = {package: {}}
            queue = deque([(package, tree[package], 0)])

            while queue:
                package, node, depth = queue.popleft()

                if depth >= max_depth:
                    continue

                deps = sample_deps.get(package, [])
                for dep in deps:
                    node[dep] = {}
                    queue.append((dep, node[dep], depth + 1))

            return tree

        self.dependencies = build_deps_tree(
            self.config['package_name'],
            max_depth=self.config['max_depth']
        )

    def _output_results(self):
        """Вывод результатов в указанном формате"""
        if self.config['output_format'] == 'tree':
            self._print_tree()
        elif self.config['output_format'] == 'list':
            self._print_list()
        else:
            self._print_json()

    def _print_tree(self):
        """Вывод в формате ASCII-дерева"""
        print("Дерево зависимостей:")
        print()
        self._print_tree_node(self.dependencies, "")

    def _print_tree_node(self, node, prefix):
        """Рекурсивный вывод узлов дерева"""
        items = list(node.items())
        for i, (package, deps) in enumerate(items):
            connector = "└── " if i == len(items) - 1 else "├── "
            print(f"{prefix}{connector}{package}")

            new_prefix = prefix + ("    " if i == len(items) - 1 else "│   ")
            if deps:
                self._print_tree_node(deps, new_prefix)

    def _print_list(self):
        """Вывод в формате списка"""
        print("Список зависимостей:")

        def collect_deps(node, depth=0):
            deps = []
            for package, children in node.items():
                deps.append((package, depth))
                deps.extend(collect_deps(children, depth + 1))
            return deps

        all_deps = collect_deps(self.dependencies)
        for package, depth in all_deps:
            indent = "  " * depth
            print(f"{indent}- {package}")

    def _print_json(self):
        """Вывод в JSON-подобном формате (упрощенный)"""
        print("Зависимости в формате JSON:")
        import json
        print(json.dumps(self.dependencies, indent=2, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(
        description='Анализатор зависимостей пакетов')
    parser.add_argument('--config', '-c', default='config.ini',
                        help='Путь к конфигурационному файлу (по умолчанию: config.ini)')
    parser.add_argument('--create-config', action='store_true',
                        help='Создать конфигурационный файл с настройками по умолчанию')

    args = parser.parse_args()

    try:
        config_manager = DependencyAnalyzerConfig(args.config)

        if args.create_config:
            config_manager.create_default_config()
            return

        # Загрузка конфигурации
        config = config_manager.load_config()

        # Вывод загруженных параметров
        print("=" * 60)
        print("Параметры анализатора зависимостей:")
        print("=" * 60)
        for key, value in config.items():
            print(f"  {key}: {value}")
        print("=" * 60)
        print()

        # Запуск анализа
        analyzer = DependencyAnalyzer(config)
        analyzer.analyze_dependencies()

    except ConfigError as e:
        print(f"Ошибка конфигурации: {e}")
        print("Используйте --create-config для создания файла конфигурации по умолчанию")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nПрограмма прервана пользователем")
        sys.exit(1)
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
