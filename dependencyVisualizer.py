import argparse
import configparser
import os
import sys
import json
from typing import Dict, Any, List, Tuple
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

        self.process_dependency_analysis()

        self._output_results()

    def process_dependency_analysis(self):
        """Анализ зависимостей"""
        if self.config['work_mode'] == 'remote':
            if not validators.url(self.config['repository_url']):
                print('URL репозитория имеет некорректный формат')
                exit(-1)
            # GroupId корневого пакета берется из конфига
            print(f"GroupID (из config.ini): {self.config['package_name']}")
            print('Введите ArtifactId (например, spring-boot-starter)')
            artifactId = input()
            print('Введите версию пакета (например, 2.5.6)')
            version = input()

            self.dependencies = self.get_all_maven_dependencies(
                artifactId, version, self.config['max_depth']
            )
        elif self.config['work_mode'] == 'local':
            graph = self._load_graph_data(self.config['repository_url'])
            self.dependencies = self.get_all_local_dependencies(self.config['package_name'], graph, self.config['max_depth'])
        elif self.config['work_mode'] == 'local_reverse':
            graph = self._load_graph_data(self.config['repository_url'])
            self.dependencies = self.get_all_reverse_dependencies(self.config['package_name'], graph, self.config['max_depth'])

    def get_all_maven_dependencies(self, artifact_id: str, version: str, max_depth: int = 3):
        """
        Обходит зависимости Maven и строит дерево.
        """
        base_url = self.config['repository_url']

        root_group_id = self.config['package_name']
        root_group_path = root_group_id.replace('.', '/')

        root_key = f"{root_group_id}:{artifact_id}:{version}"
        tree = {root_key: {}}

        # Стек для DFS (обхода в глубину)
        # Формат: (artifactId, version, group_path, current_depth, node_to_fill)
        # node_to_fill - это *ссылка* на словарь в `tree`, куда мы будем добавлять дочерние элементы
        stack = [(artifact_id, version, root_group_path, 0, tree[root_key])]

        # Множество для отслеживания посещенных зависимостей, чтобы избежать циклов
        visited = set()

        while stack:
            current_artifact, current_version, current_group_path, current_depth, parent_node = stack.pop()

            dependency_key = f"{current_group_path.replace('/', '.')}:{current_artifact}:{current_version}"

            # Пропускаем, если уже обрабатывали или версия не определена
            if dependency_key in visited or current_version == 'N/A':
                continue

            # Проверяем максимальную глубину
            if current_depth >= max_depth:
                print(
                    f"Достигнута максимальная глубина {max_depth} для {dependency_key}")
                continue

            # Формируем URL к .pom файлу
            pom_url = f"{base_url}/{current_group_path}/{current_artifact}/{current_version}/{current_artifact}-{current_version}.pom"
            print(f"Анализ: {pom_url}")

            try:
                with urllib.request.urlopen(pom_url) as response:
                    pom_content = response.read().decode('utf-8')

                root = ET.fromstring(pom_content)
                namespace = {'maven': 'http://maven.apache.org/POM/4.0.0'}

                # Получаем зависимости обрабатываемого пакета
                deps_elem = root.find('.//maven:dependencies', namespace)
                if deps_elem:
                    # Проходим по всем зависимостям
                    for dep in deps_elem.findall('maven:dependency', namespace):
                        group_id_elem = dep.find('maven:groupId', namespace)
                        artifact_id_elem = dep.find(
                            'maven:artifactId', namespace)
                        version_elem = dep.find('maven:version', namespace)

                        # Пропускаем тестовые зависимости
                        scope_elem = dep.find('maven:scope', namespace)
                        if scope_elem is not None and scope_elem.text == 'test':
                            continue

                        if group_id_elem is not None and artifact_id_elem is not None:
                            dep_group = group_id_elem.text
                            dep_artifact = artifact_id_elem.text
                            dep_version = version_elem.text if version_elem.text is not None else 'N/A'

                            # Создаем ключ для новой зависимости
                            dep_key_str = f"{dep_group}:{dep_artifact}:{dep_version}"
                            dep_group_path = dep_group.replace('.', '/')

                            # Создаем новый пустой узел (словарь) для этой зависимости
                            new_node = {}
                            # Добавляем его в родительский узел
                            parent_node[dep_key_str] = new_node
                            
                            visited.add(dependency_key)
                            # Добавляем эту зависимость в стек для дальнейшего обхода
                            # new_node передается как будущий родитель
                            stack.append(
                                (dep_artifact, dep_version, dep_group_path, current_depth + 1, new_node))

            except urllib.error.HTTPError as e:
                print(
                    f"Ошибка (HTTP): Не удалось загрузить {pom_url}: {e.code}")
                # Добавляем ошибку в дерево для наглядности
                parent_node[f"ОШИБКА (HTTP {e.code}): {dependency_key}"] = {}
            except Exception as e:
                print(f"Ошибка: Не удалось обработать {pom_url}: {e}")
                parent_node[f"ОШИБКА ({type(e).__name__}): {dependency_key}"] = {
                }

        return tree  # Возвращаем полностью построенное дерево
    
    def _load_graph_data(self, filepath: str):
        print(f"Загрузка графа зависимостей из: {filepath}")
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"ОШИБКА: Файл не найден по пути {filepath}")
            exit(-1)
        except json.JSONDecodeError:
            print(f"ОШИБКА: Неверный формат JSON в файле {filepath}")
            exit(-1)
        except Exception as e:
            print(f"ОШИБКА при загрузке файла: {e}")
            exit(-1)
    
    def get_all_local_dependencies(self, root_package: str, graph: dict, max_depth: int = 3):
        if root_package not in graph:
            return {root_package: {"ОШИБКА": "Пакет не найден в графе."}}
        
        root_key = root_package
        tree: Dict[str, Any] = {root_key: {}}

        # Стек для DFS (обхода в глубину)
        # Формат: (package_name, current_depth, node_to_fill)
        # node_to_fill - это ссылка на словарь в tree, куда мы будем добавлять дочерние элементы
        stack = [(root_package, 0, tree[root_key])]

        visited = set()

        print(f"--- Начинаем обход зависимостей для {root_package} ---")

        while stack:
            current_package, current_depth, parent_node = stack.pop()
            
            print(f"{'  ' * current_depth}Анализ: {current_package} (глубина {current_depth})")

            # Проверяем максимальную глубину
            if current_depth >= max_depth:
                print(f"{'  ' * current_depth}Достигнута максимальная глубина {max_depth} для {current_package}")
                continue

            # Получаем прямые зависимости из загруженного графа
            dependencies = graph.get(current_package, [])
            
            for dep_package in dependencies:
                # Ключ новой зависимости - это просто ее имя
                dep_key_str = dep_package
                
                # Обнаружение цикла или повторного узла в графе
                if dep_key_str in visited:
                    # Цикл или уже обработанный узел. Добавляем его в дерево, но не обходим.
                    print(f"{'  ' * (current_depth + 1)}--> {dep_key_str} (ПОВТОР/ЦИКЛ: пропуск обхода)")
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

        return tree # Возвращаем полностью построенное дерево

    def _invert_graph(self, graph: Dict[str, List[str]]) -> Dict[str, List[str]]:
        """
        Инвертирует граф зависимостей. 
        В исходном графе: A -> [B] (A зависит от B)
        В инвертированном: B -> [A] (B используется A)
        """
        inverted_graph = {pkg: [] for pkg in graph}
        
        # Убедимся, что все пакеты, упомянутые как зависимости, 
        # также присутствуют в качестве ключей в инвертированном графе
        all_packages = set(graph.keys())
        for dependencies in graph.values():
            all_packages.update(dependencies)

        # Инициализируем все узлы в инвертированном графе
        for pkg in all_packages:
            if pkg not in inverted_graph:
                inverted_graph[pkg] = []

        # Инвертируем связи
        for consumer, dependencies in graph.items():
            for dependency in dependencies:
                # consumer зависит от dependency.
                # В инвертированном графе dependency является потребителем для consumer.
                # То есть dependency является "обратной зависимостью" для consumer.
                # dependency -> [consumer]
                inverted_graph[dependency].append(consumer)

        return inverted_graph

    def get_all_reverse_dependencies(self, root_package: str, graph: dict, max_depth: int = 3) -> Dict[str, Any]:
        """
        Обходит инвертированный граф зависимостей и строит дерево.
        """
        # 1. Инвертируем исходный граф
        reverse_graph = self._invert_graph(graph)

        if root_package not in reverse_graph:
            return {root_package: {"ОШИБКА": "Пакет не найден в графе потребителей."}}

        root_key = root_package
        # Дерево теперь показывает, кто использует root_package
        tree = {root_key: {}}

        # Стек для DFS (обхода в глубину)
        # Формат: (package_name, current_depth, node_to_fill)
        stack = [(root_package, 0, tree[root_key])]

        # Множество для отслеживания посещенных узлов, чтобы избежать циклов
        # (обратные циклы также возможны, например A->B и B->A)
        visited = set()
        
        print(f"--- Начинаем обход ОБРАТНЫХ зависимостей для {root_package} ---")

        while stack:
            current_package, current_depth, parent_node = stack.pop()
            
            if current_package in visited and current_package != root_package:
                # Если текущий узел уже был посещен в какой-либо ветке, 
                # мы можем считать это циклом в контексте обхода всего графа,
                # или же это просто повтор, который мы не хотим обходить заново.
                # Для дерева потребителей лучше не добавлять его в стек повторно.
                # Продолжаем, но узел, который мы обрабатывали, уже был в стеке 
                # и мы его обходим. Нам нужно проверять, не был ли уже добавлен 
                # потребитель в родительский узел.
                pass 

            print(f"{'  ' * current_depth}Потребитель: {current_package} (глубина {current_depth})")

            # Проверяем максимальную глубину
            if current_depth >= max_depth:
                print(f"{'  ' * current_depth}Достигнута максимальная глубина {max_depth} для {current_package}")
                continue

            # Получаем прямых потребителей из инвертированного графа
            consumers = reverse_graph.get(current_package, [])
            
            for consumer_package in consumers:
                consumer_key_str = consumer_package
                
                # Обнаружение цикла. Поскольку мы строим дерево, 
                # мы проверяем, не вернет ли нас этот потребитель к корню или уже посещенному узлу.
                if consumer_key_str in visited:
                    print(f"{'  ' * (current_depth + 1)}--> {consumer_key_str} (ЦИКЛ/ПОВТОР: пропуск обхода)")
                    continue

                # Создаем новый пустой узел (словарь) для этого потребителя
                new_node = {}
                # Добавляем его в родительский узел
                parent_node[consumer_key_str] = new_node
                
                # Добавляем в visited и помещаем в стек для дальнейшего обхода
                visited.add(consumer_key_str)
                stack.append(
                    (consumer_package, current_depth + 1, new_node)
                )

        return tree

    def _output_results(self):
        """Вывод результатов в указанном формате"""
        if self.config['output_format'] == 'ASCII_tree':
            self._print_tree()
        elif self.config['output_format'] == 'PlantUML':
            self._print_plantuml()
        else:
            print('Некорректный формат вывода')
            exit(-1)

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

    def _print_plantuml(self):
        """
        Вывод графа зависимостей в формате PlantUML.
        Этот метод "сплющивает" дерево в граф, 
        показывая уникальные связи.
        """
        print("Диаграмма PlantUML:")
        print("(Скопируйте этот код в PlantUML-редактор, например, https://www.planttext.com/)")
        print("-" * 50)
        print("@startuml")
        print("skinparam componentStyle uml2") # Используем стиль компонентов

        # Множество для отслеживания уже напечатанных связей
        # (чтобы избежать дублирования, если на один пакет ссылаются из разных веток)
        printed_relations = set()

        # Начинаем рекурсивный обход с корня
        for root_package, children in self.dependencies.items():
            # Объявляем корневой компонент
            print(f'\n  component "{root_package}"')
            
            # Запускаем рекурсию для его дочерних элементов
            self._print_plantuml_node(
                root_package, children, printed_relations
            )

        print("@enduml")
        print("-" * 50)

    def _print_plantuml_node(self, parent_name: str, children_node: Dict, printed_relations: set):
        """
        Рекурсивный помощник для генерации связей PlantUML.

        :param parent_name: Имя родительского пакета (компонента)
        :param children_node: Словарь его прямых зависимостей
        :param printed_relations: Множество для отслеживания связей
        """
        if not children_node:
            return

        for child_name, grand_children_node in children_node.items():
            
            # Мы используем кавычки, чтобы PlantUML
            # корректно обработал имена с ':', '-' и т.д.
            parent_clean = f'"{parent_name}"'
            child_clean = f'"{child_name}"'

            # Ключ связи, чтобы проверять на дубликаты
            relation_key = (parent_clean, child_clean)

            if relation_key not in printed_relations:
                # Печатаем связь "Родитель --> Потомок"
                print(f"  {parent_clean} --> {child_clean}")
                printed_relations.add(relation_key)

            # Рекурсивно уходим вглубь
            if grand_children_node:
                # Теперь 'child_name' становится родителем
                self._print_plantuml_node(
                    child_name, grand_children_node, printed_relations
                )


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
        sys.exit(-1)
    except KeyboardInterrupt:
        print("\nПрограмма прервана пользователем")
        sys.exit(-1)
    except Exception as e:
        print(f"Неожиданная ошибка: {e}")
        sys.exit(-1)


if __name__ == "__main__":
    main()
