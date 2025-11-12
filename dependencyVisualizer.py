import argparse
import configparser
import os
import sys
import json
from typing import Dict, Any, List
import xml.etree.ElementTree as ET
import urllib.request
import urllib.error
import validators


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
                'repository_url': 'https://repo1.maven.org/maven2/',
                'work_mode': 'remote',
                'output_format': 'ASCII_tree',
                'max_depth': '3'
            }
        }

    def load_config(self):
        """Загрузка конфигурации из файла
        
        Загружает настройки из **ini** файла, указанного в ***config_path***"""

        # Проверяем существование config-файла
        if not os.path.exists(self.config_path):
            raise ConfigError(
                f"Конфигурационный файл '{self.config_path}' не найден")

        # Считываем настройки
        try:
            self.config.read(self.config_path, encoding='utf-8')
            # Проверяем наличие нужной секции в .ini файле
            if 'analyzer' not in self.config:
                raise ConfigError(
                    "Секция 'analyzer' не найдена в конфигурационном файле")
            # Проверяем корректность настроек
            self.config = self._validate_config()
            return self.config

        except configparser.Error as e:
            raise ConfigError(f"Ошибка парсинга конфигурационного файла: {e}")

    def _validate_config(self):
        """Валидация параметров конфигурации
        
        Проверяет корректность настроек и возвращает словарь с настройками"""

        # Получаем настройки в используемой секции ini-файла
        analyzer_section = self.config['analyzer']

        # Проверка обязательных параметров
        required_params = ['package_name', 'repository_url', 'work_mode']
        for param in required_params:
            if param not in analyzer_section:
                raise ConfigError(
                    f"Обязательный параметр '{param}' отсутствует в конфигурации")

        # Собираем словарь со всеми настройками 
        # (включая необязательные, им задаём значения по умолчанию)
        config_dict = {
            'package_name': analyzer_section['package_name'],
            'repository_url': analyzer_section['repository_url'],
            'work_mode': analyzer_section['work_mode'],
            'output_format': analyzer_section.get('output_format', 'ASCII_tree'),
            'max_depth': int(analyzer_section.get('max_depth', 3))
        }

        # Валидация work_mode
        valid_modes = ['remote', 'local', 'local_reverse']
        if config_dict['work_mode'] not in valid_modes:
            raise ConfigError(
                f"Недопустимый режим работы: {config_dict['work_mode']}. Допустимые значения: {valid_modes}")

        # Валидация output_format
        valid_formats = ['ASCII_tree', 'PlantUML']
        if config_dict['output_format'] not in valid_formats:
            raise ConfigError(
                f"Недопустимый формат вывода: {config_dict['output_format']}. Допустимые значения: {valid_formats}")

        # Валидация max_depth
        if config_dict['max_depth'] < 1:
            raise ConfigError(
                "Максимальная глубина анализа должна быть положительным числом")

        # Возвращаем словарь с корректными настройками
        return config_dict

    def create_default_config(self):
        """Создание конфигурационного файла с настройками по умолчанию
        
        Создаёт в пути к конфигурационному файлу (по умолчанию config.ini в текущей папке)
        файл с настройками по умолчанию"""
        # Пробуем создать конфигурационный файл 
        # и записать в него настройки по умолчанию
        try:
            # Считываем стандартные настройки
            self.config.read_dict(self.default_config)
            # Записываем в файл по указанному пути
            with open(self.config_path, 'w', encoding='utf-8') as f:
                self.config.write(f)
            # Выводим лог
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
        """Анализ зависимостей пакета
        
        Запускает анализ зависимостей и выводит результат"""

        # Выводим лог анализа, в котором указываем основные параметры
        print(f"Анализ зависимостей для пакета: {self.config['package_name']}")
        print(f"Режим работы: {self.config['work_mode']}")
        print(f"Источник: {self.config['repository_url']}")
        print(f"Формат вывода: {self.config['output_format']}")
        print(f"Максимальная глубина: {self.config['max_depth']}")
        print("-" * 50)

        # Запускаем анализ зависимостей
        self.process_dependency_analysis()
        # Выводим результат
        self._output_results()

    def process_dependency_analysis(self):
        """Анализ зависимостей
        
        Получает зависимости в соответствии с *выбранными настройками*
        и сохраняет их в ***self.dependencies***"""

        # Если работаем с удалённым репозиторием (repo1.maven.org)
        if self.config['work_mode'] == 'remote':
            # Проверяем, что в адресе репозитория корректный URL
            if not validators.url(self.config['repository_url']):
                print('URL репозитория имеет некорректный формат')
                exit(-1)
            # Получаем GroupId пакета из настроек
            print(f"GroupID (из config.ini): {self.config['package_name']}")
            # Запрашиваем у пользователя ArtifactId и Version пакета
            print('Введите ArtifactId (например, spring-boot-starter)')
            artifactId = input()
            print('Введите версию пакета (например, 2.5.6)')
            version = input()
            # Получаем и сохраняем зависимости
            self.dependencies = self.get_all_maven_dependencies(
                artifactId, version, self.config['max_depth']
            )
        # Если работаем с локальным репозиторием и получаем прямые зависимости
        elif self.config['work_mode'] == 'local':
            # Загружаем граф зависимостей из json-файла
            graph = self._load_graph_data(self.config['repository_url'])
            # Получаем и сохраняем зависимости
            self.dependencies = self.get_all_local_dependencies(self.config['package_name'], graph, self.config['max_depth'])
        # Если работаем с локальным репозиторием и получаем обратные зависимости 
        # (пакеты, зависящие от указанного)
        elif self.config['work_mode'] == 'local_reverse':
            # Загружаем граф зависимостей из json-файла
            graph = self._load_graph_data(self.config['repository_url'])
            # Получаем и сохраняем зависимости
            self.dependencies = self.get_all_reverse_dependencies(self.config['package_name'], graph, self.config['max_depth'])

    def get_all_maven_dependencies(self, artifact_id: str, version: str, max_depth: int = 3):
        """Обходит зависимости в Maven-репозитории и строит дерево зависимостей
       
        Возвращает словарь зависимостей"""

        # Получаем URL репозитория
        base_url = self.config['repository_url']
        # Получаем GroupId корневого пакета
        root_group_id = self.config['package_name']
        # Изменяем его, превращая в часть URL-адреса
        root_group_path = root_group_id.replace('.', '/')
        # Составляем ключ для словаря 
        # и начинаем построение дерева зависимостей
        root_key = f"{root_group_id}:{artifact_id}:{version}"
        tree = {root_key: {}}

        # Стек для DFS (обхода в глубину)
        # Формат: (artifactId, version, group_path, current_depth, node_to_fill)
        # node_to_fill - это ссылка на словарь в tree, куда мы будем добавлять дочерние элементы
        stack = [(artifact_id, version, root_group_path, 0, tree[root_key])]

        # Множество для отслеживания посещенных зависимостей, чтобы избежать циклов
        visited = set()

        # Проходимся по стеку в глубину, пока он не закончится
        while stack:
            # Получаем данные текущего пакета
            current_artifact, current_version, current_group_path, current_depth, parent_node = stack.pop()
            # Создаём ключ для текущего пакета
            dependency_key = f"{current_group_path.replace('/', '.')}:{current_artifact}:{current_version}"

            # Пропускаем, если уже обрабатывали или версия не определена / версия указана в виде переменной
            if dependency_key in visited or current_version == 'N/A' or '$' in current_version:
                continue

            # Добавляем пакет в множество пройденных элементов
            visited.add(dependency_key)

            # Проверяем максимальную глубину
            if current_depth >= max_depth:
                continue

            # Формируем URL к .pom файлу
            pom_url = f"{base_url}/{current_group_path}/{current_artifact}/{current_version}/{current_artifact}-{current_version}.pom"

            # Пробуем получить зависимости из репозитория
            try:
                # Получаем pom-файл
                with urllib.request.urlopen(pom_url) as response:
                    pom_content = response.read().decode('utf-8')
                # Парсим xml-файл
                root = ET.fromstring(pom_content)
                # Создаём пространство имён xmlns
                namespace = {'maven': 'http://maven.apache.org/POM/4.0.0'}

                # Получаем зависимости обрабатываемого пакета
                deps_elem = root.find('.//maven:dependencies', namespace)
                # Парсим зависимости, если они есть
                if deps_elem:
                    # Проходим по всем зависимостям
                    for dep in deps_elem.findall('maven:dependency', namespace):

                        # Получаем GroupId
                        group_id_elem = dep.find('maven:groupId', namespace)
                        # Получаем ArtifactId
                        artifact_id_elem = dep.find(
                            'maven:artifactId', namespace)
                        # Получаем Version
                        version_elem = dep.find('maven:version', namespace)

                        # Пропускаем тестовые зависимости
                        scope_elem = dep.find('maven:scope', namespace)
                        if scope_elem is not None and scope_elem.text == 'test':
                            continue

                        # Если есть GroupId и ArtifactId
                        if group_id_elem is not None and artifact_id_elem is not None:
                            # Преобразуем их в текст
                            dep_group = group_id_elem.text
                            dep_artifact = artifact_id_elem.text
                            dep_version = version_elem.text if version_elem.text is not None else 'N/A'

                            # Создаем ключ для новой зависимости
                            dep_key_str = f"{dep_group}:{dep_artifact}:{dep_version}"
                            # Меняем GroupId под формат URL-адреса
                            dep_group_path = dep_group.replace('.', '/')

                            # Создаем новый пустой узел (словарь) для этой зависимости
                            new_node = {}
                            # Добавляем его в родительский узел
                            parent_node[dep_key_str] = new_node
                            

                            # Добавляем эту зависимость в стек для дальнейшего обхода
                            # new_node передается как будущий родитель
                            stack.append(
                                (dep_artifact, dep_version, dep_group_path, current_depth + 1, new_node))

            except urllib.error.HTTPError as e:
                print(
                    f"Ошибка (HTTP): Не удалось загрузить {pom_url}: {e.code}")
            except Exception as e:
                print(f"Ошибка: Не удалось обработать {pom_url}: {e}")

        # Возвращаем полностью построенное дерево
        return tree
    
    def _load_graph_data(self, filepath: str):
        """Загружает граф зависимостей
        
        Возвращает обработанный json-файл"""
        
        # Выводим лог о загрузке графа
        print(f"Загрузка графа зависимостей из: {filepath}")
        # Пробуем загрузить граф по указанному пути
        try:
            # Вовзращаем обработанный json-файл с графом зависимостей
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Ошибка: Файл не найден по пути {filepath}")
            exit(-1)
        except json.JSONDecodeError:
            print(f"Ошибка: Неверный формат JSON в файле {filepath}")
            exit(-1)
        except Exception as e:
            print(f"Ошибка при загрузке файла: {e}")
            exit(-1)
    
    def get_all_local_dependencies(self, root_package: str, graph: dict, max_depth: int = 3):
        """Обходит зависимости в локальном репозитории и строит дерево зависимостей
       
        Возвращает словарь зависимостей"""

        # Проверяем, что требуемый элемент есть в графе
        if root_package not in graph:
            print(f'Ошибка! {root_package} не найден в графе зависимостей!')
            exit(-1)
        
        # Начинаем строить дерево зависимостей
        tree = {root_package: {}}

        # Стек для DFS (обхода в глубину)
        # Формат: (package_name, current_depth, node_to_fill)
        # node_to_fill - это ссылка на словарь в tree, куда мы будем добавлять дочерние элементы
        stack = [(root_package, 0, tree[root_package])]

        # Создаём множество посещённых элементов для устранения циклических обходов
        visited = set()

        # Проходимся по стеку в глубину, пока он не закончится
        while stack:
            # Получаем данные текущего элемента
            current_package, current_depth, parent_node = stack.pop()

            # Проверяем максимальную глубину
            if current_depth >= max_depth:
                continue

            # Получаем прямые зависимости из загруженного графа
            dependencies = graph.get(current_package, [])
            
            # Перебираем зависимости
            for dep_package in dependencies:
                # Ключ новой зависимости - это просто ее имя
                dep_key_str = dep_package
                
                # Обнаружение цикла или повторного узла в графе
                if dep_key_str in visited:
                    continue

                # Создаем новый пустой узел (словарь) для этой зависимости
                new_node: Dict[str, Any] = {}
                # Добавляем его в родительский узел
                parent_node[dep_key_str] = new_node
                
                # Добавляем в visited и помещаем в стек для дальнейшего обхода
                visited.add(dep_key_str)
                stack.append(
                    (dep_package, current_depth + 1, new_node)
                )

        # Возвращаем полностью построенное дерево
        return tree

    def _invert_graph(self, graph):
        """Инвертирует граф зависимостей

        Возвращает словарь инвертированных зависимостей"""
        
        # Создаём пустой словарь с зависимостями
        inverted_graph = {pkg: [] for pkg in graph}
        
        # Проверим, что узлы, находящиеся в списке зависимостей
        # есть в словаре
        all_packages = set(graph.keys())
        # Добавим зависимости в множество
        for dependencies in graph.values():
            all_packages.update(dependencies)
        # Проверим, что все ключи из множества есть в словаре
        for pkg in all_packages:
            if pkg not in inverted_graph:
                inverted_graph[pkg] = []

        # Инвертируем связи
        for consumer, dependencies in graph.items():
            for dependency in dependencies:
                inverted_graph[dependency].append(consumer)

        # Возвращаем инвертированный граф зависимостей
        return inverted_graph

    def get_all_reverse_dependencies(self, root_package: str, graph: dict, max_depth: int = 3) -> Dict[str, Any]:
        """Обходит инвертированный граф зависимостей и строит дерево
        
        Возвращает словарь зависимостей"""

        # Инвертируем исходный граф
        reverse_graph = self._invert_graph(graph)
        
        # Проверяем наличие нужного элемента в графе
        if root_package not in reverse_graph:
            print(f'Ошибка! {root_package} не найден в графе зависимостей')
            exit(-1)

        # Создаём словарь с зависимостями
        tree = {root_package: {}}

        # Стек для DFS (обхода в глубину)
        # Формат: (package_name, current_depth, node_to_fill)
        stack = [(root_package, 0, tree[root_package])]

        # Множество для отслеживания посещенных узлов, чтобы избежать циклов
        visited = set()

        # Проходим по стеку, пока он не закончится
        while stack:
            # Получаем данные текущего элемента
            current_package, current_depth, parent_node = stack.pop()

            # Проверяем максимальную глубину
            if current_depth >= max_depth:
                continue

            # Получаем зависящие элементы
            consumers = reverse_graph.get(current_package, [])
            
            # Проходим по всем зависящим элементам
            for consumer_package in consumers:
                consumer_key_str = consumer_package
                
                # Если элемент уже был обработан - пропускаем
                if consumer_key_str in visited:
                    continue

                # Создаем новый пустой узел для этого элемента
                new_node = {}
                # Добавляем его в родительский узел
                parent_node[consumer_key_str] = new_node
                
                # Добавляем в visited и помещаем в стек для дальнейшего обхода
                visited.add(consumer_key_str)
                stack.append(
                    (consumer_package, current_depth + 1, new_node)
                )

        # Возвращаем построенное дерево
        return tree

    def _output_results(self):
        """Вывод результатов в указанном формате"""

        # Если требуется вывод в виде ASCII дерева
        if self.config['output_format'] == 'ASCII_tree':
            self._print_tree_node(self.dependencies, "")
        # Если требуется код для PlantUML
        elif self.config['output_format'] == 'PlantUML':
            self._print_plantuml()
        else:
            print('Некорректный формат вывода')
            exit(-1)

    def _print_tree_node(self, node, prefix):
        """Рекурсивный вывод узлов дерева в виде ASCII дерева"""

        # Получаем список элементов
        items = list(node.items())
        
        # Перебираем пронумерованные пары из элемента и его зависимостей
        for i, (package, deps) in enumerate(items):
            # Определяем вид соединителя
            connector = "└── " if i == len(items) - 1 else "├── "
            print(f"{prefix}{connector}{package}")
            # Определяем вид префикса
            new_prefix = prefix + ("    " if i == len(items) - 1 else "│   ")
            # Если есть зависимости, запускаем построение узла для них
            if deps:
                self._print_tree_node(deps, new_prefix)

    def _print_plantuml(self):
        """Вывод графа зависимостей в формате PlantUML
        
        Выводит код для PlantUML редактора"""

        # Выводим вспомогательное сообщение
        print("Диаграмма PlantUML:")
        print("(Скопируйте этот код в PlantUML-редактор, например, https://www.planttext.com/)")
        print("-" * 50)
        print("@startuml")
        print("skinparam componentStyle uml2")

        # Множество обработанных элементов для избежания циклов
        printed_relations = set()

        # Начинаем рекурсивный обход с корня
        for root_package, children in self.dependencies.items():
            # Объявляем корневой компонент
            print(f'\n  component "{root_package}"')
            
            # Запускаем рекурсию для его дочерних элементов
            self._print_plantuml_node(
                root_package, children, printed_relations
            )

        # Выводим последние строки форматирования PlantUML
        print("@enduml")
        print("-" * 50)

    def _print_plantuml_node(self, parent_name: str, children_node: Dict, printed_relations: set):
        """Рекурсивный вывод связей в формате PlantUML
        
        Выводит код для PlantUML редактора"""

        # Если нет зависимостей - пропускаем элемент
        if not children_node:
            return

        # Перебираем зависимости
        for child_name, grand_children_node in children_node.items():
            
            # Мы используем кавычки, чтобы PlantUML
            # корректно обработал имена с ':', '-' и т.д.
            parent_clean = f'"{parent_name}"'
            child_clean = f'"{child_name}"'

            # Ключ связи, чтобы проверять на дубликаты
            relation_key = (parent_clean, child_clean)

            if relation_key not in printed_relations:
                # Печатаем связь Родитель - Потомок
                print(f"  {parent_clean} --> {child_clean}")
                printed_relations.add(relation_key)

            # Рекурсивно уходим вглубь
            if grand_children_node:
                # Теперь child_name становится родителем
                self._print_plantuml_node(
                    child_name, grand_children_node, printed_relations
                )


def main():

    # Создаём и настраиваем парсер аргументов из командной строки
    parser = argparse.ArgumentParser(
        description='Анализатор зависимостей пакетов')
    parser.add_argument('--config', '-c', default='config.ini',
                        help='Путь к конфигурационному файлу (по умолчанию: config.ini)')
    parser.add_argument('--create-config', action='store_true',
                        help='Создать конфигурационный файл с настройками по умолчанию')
    # Парсим аргументы
    args = parser.parse_args()

    try:
        # Создаём менеджер настроек
        config_manager = DependencyAnalyzerConfig(args.config)
        # Если пользователь запросил создание config-файла
        if args.create_config:
            # Создаём файл настроек по умолчанию
            config_manager.create_default_config()
            return

        # Загружаем настройки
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
        sys.exit(-1)
    except KeyboardInterrupt:
        print("\nПрограмма прервана пользователем")
        sys.exit(-1)
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")
        sys.exit(-1)


if __name__ == "__main__":
    main()
