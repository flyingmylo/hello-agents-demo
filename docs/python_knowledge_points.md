# Python 知识点总结

> 源自本项目 ReAct agent 开发过程中遇到的实际类型问题（Python 3.12+，配合 mypy / basedpyright strict 模式）。

## 目录

- [1. 类型注解的现代写法](#1-类型注解的现代写法)
- [2. `Any` 与 `Unknown`](#2-any-与-unknown)
- [3. 联合类型与方法解析：为什么会出现 "partially unknown"](#3-联合类型与方法解析为什么会出现-partially-unknown)
- [4. TypedDict：为字典结构提供精确类型](#4-typeddict为字典结构提供精确类型)
- [5. Callable 的正确用法](#5-callable-的正确用法)
- [6. 类型收窄（Type Narrowing）](#6-类型收窄type-narrowing)
- [7. 实例方法 vs 类调用：self 的隐式绑定](#7-实例方法-vs-类调用self-的隐式绑定)
- [8. 第三方库缺少类型存根（stub）的处理](#8-第三方库缺少类型存根stub的处理)
- [9. 常见易犯错误清单](#9-常见易犯错误清单)
- [10. 工具链：uv 与虚拟环境](#10-工具链uv-与虚拟环境)
- [11. `@final` 装饰器与 `reportUnannotatedClassAttribute`](#11-final-装饰器与-reportunannotatedclassattribute)
- [12. `reportPossiblyUnboundVariable`：变量可能未绑定](#12-reportpossiblyunboundvariable变量可能未绑定)
- [13. `reportUnknownVariableType`：空容器无类型注解](#13-reportunknownvariabletype空容器无类型注解)
- [14. `dataclass`：自动生成样板方法的数据容器](#14-dataclass自动生成样板方法的数据容器)
- [15. `sys.path` 与模块导入机制](#15-syspath-与模块导入机制)
- [16. `super()`：父类方法调用与 MRO](#16-super父类方法调用与-mro)
- [17. `enumerate` 与 `reversed`：惰性迭代器](#17-enumerate-与-reversed惰性迭代器)
- [18. 可迭代对象（Iterable）与迭代协议](#18-可迭代对象iterable与迭代协议)
- [19. 字典常用 API](#19-字典常用-api)
- [20. `ast.literal_eval`：安全解析字面量](#20-astliteral_eval安全解析字面量)

---

## 1. 类型注解的现代写法

### PEP 585：内置集合直接泛型化（Python 3.9+）

不再需要 `typing.Dict` / `typing.List` / `typing.Tuple`，直接用内置类型：

```python
# ❌ 旧写法（已废弃，需导入）
from typing import Dict, List
def f() -> Dict[str, List[int]]: ...

# ✅ 新写法（无需导入）
def f() -> dict[str, list[int]]: ...
```

- Python 3.9+：直接使用
- Python 3.7/3.8：需加 `from __future__ import annotations`（注解延迟求值为字符串）

### 仍需从 `typing` 导入的类型

| 类型 | 导入方式 | 说明 |
|---|---|---|
| `Any` | `from typing import Any` | 无内置替代，必须导入 |
| `TypedDict` | `from typing import TypedDict` | 结构化字典类型 |
| `Callable` | `from collections.abc import Callable` | ⚠️ 注意是 `collections.abc`（带点号），不是 `collections_abc` |
| `Optional[X]` | 可用 `X \| None`（3.10+）替代 | 无需导入 |

---

## 2. `Any` 与 `Unknown`

### `Any`：显式放弃类型检查

`Any` 表示"任何类型都可以"，类型检查器对该值完全放行——任何操作都合法，拼错方法名也不报错。

**basedpyright strict 模式禁止显式 `Any`**（规则 `reportAny`），报错：
```
Type "Any" is not allowed
```

解决思路：能精确描述就用精确类型（如 `TypedDict`），实在无法避免再按行豁免：

```python
data: dict[str, Any] = resp.json()  # type: ignore[reportAny]
```

### `Unknown`：隐式的 Any

`Unknown` 是 pyright/basedpyright 严格模式的概念——**代码没写 `Any`，但类型推断不出来时悄悄变成的 Any**。

- 显式 `Any`：我知道我在放弃检查
- `Unknown`：你可能**没意识到**这里失去了类型信息

strict 模式用 `reportUnknownXxx` 系列规则单独报出（如 `reportUnknownParameterType`、`reportUnknownMemberType`）。

---

## 3. 联合类型与方法解析：为什么会出现 "partially unknown"

### 问题代码

```python
def get_tool(self, name: str) -> str:
    return self.tools.get(name, {}).get("func")   # ❌
```

### 原理分析

`dict.get(key, default)` 的返回类型 = **值类型 | default 类型**。

- `self.tools` 是 `dict[str, Tool]` → 值类型 `Tool` ✅ 已知
- 默认值 `{}` 是空字典字面量 → 无法推断，为 `dict[Unknown, Unknown]` ⚠️

于是返回类型是联合：

```python
Tool | dict[Unknown, Unknown]
```

**在联合类型上调用方法时，类型检查器会分别在每个分支上解析，结果取并集**：

- `Tool`（TypedDict）分支的 `.get`：重载完全已知
- `dict[Unknown, Unknown]` 分支的 `.get`：参数和返回值都含 `Unknown`

合并后"部分分支未知"，故报：

```
Type of "get" is partially unknown   (reportUnknownMemberType)
```

### 修复

不给 `.get()` 传无法推断类型的默认值，改用 `None` + 显式判断：

```python
def get_tool(self, name: str) -> Callable[..., str] | None:
    tool = self.tools.get(name)   # Tool | None，完全已知
    if tool is None:
        return None
    return tool["func"]           # 收窄后为 Tool，类型精确
```

**经验法则**：`.get(key, default)` 的 default 类型必须与字典值类型一致且可推断，否则会污染返回类型。

---

## 4. TypedDict：为字典结构提供精确类型

当字典的键和值结构固定时，用 `TypedDict` 替代 `dict[str, Any]`：

```python
from collections.abc import Callable
from typing import TypedDict


class Tool(TypedDict):
    desc: str
    func: Callable[..., str]


class ToolExecutor:
    def __init__(self):
        # ✅ 而不是 dict[str, dict[str, Any]]
        self.tools: dict[str, Tool] = {}
```

好处：

- 拼错键名（如 `tool["descc"]`）会被类型检查器发现
- 访问 `.get("func")` 返回精确的 `Callable[..., str]`，而非 `Any`
- 满足 strict 模式要求，不触发 `reportAny`

---

## 5. Callable 的正确用法

### 导入位置

```python
from collections.abc import Callable   # ✅ 3.9+ 推荐
# from typing import Callable          # 旧写法，已废弃但仍可用
```

⚠️ 易错：模块名是 `collections.abc`（带点号的子模块）。写成 `collections_abc` 会导入失败，导致 `Callable` 成为未知符号，下游所有用到它的参数报 `Type of parameter "xxx" is unknown`。

### `callable` ≠ `Callable`

```python
def register_tool(self, name: str, func: callable):       # ❌ callable 是内置函数，不是类型
def register_tool(self, name: str, func: Callable[..., str]):  # ✅
```

- `callable(x)`：内置**函数**，判断对象是否可调用
- `Callable[..., str]`：类型注解，`...` 表示参数签名不限，返回 `str`

---

## 6. 类型收窄（Type Narrowing）

通过条件判断排除联合类型中的某些分支，让检查器确定精确类型：

```python
tool = self.tools.get(name)   # 类型：Tool | None

if tool is None:              # None 分支在此被排除
    return None

tool["func"]                  # 此处 tool 已被收窄为 Tool
```

常见收窄方式：

| 写法 | 效果 |
|---|---|
| `if x is None` / `if x is not None` | 排除/保留 `None` |
| `if isinstance(x, str)` | 收窄为 `str` |
| `if x:` | 排除"假值"（`None`、空容器等） |

---

## 7. 实例方法 vs 类调用：self 的隐式绑定

### 问题代码

```python
class ToolExecutor:
    def register_tool(self, name: str, desc: str, func: Callable[..., str]): ...

executor = ToolExecutor()
ToolExecutor.register_tool("Search", tool_desc, search)   # ❌ 报 Argument missing for parameter "func"
```

### 原理

用**类名**调用实例方法时，Python 不会自动传入实例，参数依次错位绑定：

| 形参 | 实际绑定到 |
|---|---|
| `self` | `"Search"` |
| `name` | `tool_desc` |
| `desc` | `search` 函数 |
| `func` | ❌ 没有参数了，报错 |

### 修复

用实例调用，`self` 由解释器自动填入：

```python
executor.register_tool("Search", tool_desc, search)   # ✅
```

---

## 8. 第三方库缺少类型存根（stub）的处理

mypy 报 `Stub file not found for "xxx"`（或 `Library stubs not installed`）的原因：该库没有 `py.typed` 标记，PyPI 上也没有对应的 `types-xxx` 存根包。

### 解决方案（按场景选择）

**① 按模块忽略（小项目推荐）**

```ini
# mypy.ini
[mypy-serpapi.*]
ignore_missing_imports = True
```

```toml
# pyproject.toml
[[tool.mypy.overrides]]
module = "serpapi.*"
ignore_missing_imports = true
```

```python
# 或按行豁免
from serpapi import SerpApiClient  # type: ignore[import-untyped]
```

**② 自写最小 stub（保留类型检查能力）**

```python
# stubs/serpapi/__init__.pyi
from typing import Any

class SerpApiClient:
    def __init__(self, params: dict[str, Any]) -> None: ...
    def get_dict(self) -> dict[str, Any]: ...
```

```ini
# mypy.ini
[mypy]
mypy_path = stubs
```

**③ 显式标注返回值，阻止检查器向库内深挖**

```python
results: dict[str, Any] = client.get_dict()
```

---

## 9. 常见易犯错误清单

本项目实际踩过的坑：

### 9.1 f-string 相关

```python
f"请求错误：${e}"          # ❌ $ 是 shell 风格，会原样输出；应为 {e}
f"工具：{name} 已注册"      # ❌ 只构造了字符串就丢弃，没有 print / return，内容丢失
```

### 9.2 字典键名拼写错误不会被 `in` 检查拦住

```python
if "knowledge_graph" in results and "description" in results["knowedge_graph"]:
    #                                          ^^^^^^^ 拼写错误，运行时必抛 KeyError
```

### 9.3 `str.join()` 要求元素全是 str

```python
"\n".join(results["answer_box_list"])   # ❌ 元素是 dict，抛 TypeError
# 需先提取文本字段：
"\n\n".join(item.get("title", "") for item in results["answer_box_list"])
```

### 9.4 异常捕获范围过窄

```python
except ValueError as e:   # ❌ 网络错误、KeyError、TypeError 都拦不住
except Exception as e:    # ✅ 工具函数边界建议宽捕获，保证返回类型契约（str）
```

### 9.5 返回类型注解与实际返回值不符

```python
def get_tool(self, name: str) -> str:
    return self.tools.get(name)["func"]   # ❌ 实际返回 Callable | None，不是 str
```

类型注解是**契约**：strict 模式下注解与实现不一致会直接报错。

---

## 10. 工具链：uv 与虚拟环境

使用 uv 管理的项目（有 `uv.lock`），**不必手动 `source .venv/bin/activate`**：

```bash
uv run python src/main.py   # 自动使用项目 .venv，且运行前同步依赖
uv run mypy src/
```

其他免激活方案：

- **VS Code**：`Cmd+Shift+P` → `Python: Select Interpreter` → 选 `./.venv/bin/python`，新开终端自动激活
- **direnv**：项目根目录放 `.envrc`（内容 `source .venv/bin/activate`），`cd` 进入自动激活

---

## 11. `@final` 装饰器与 `reportUnannotatedClassAttribute`

> 来源：`planner.py` 第 24 行 — `self.llm_client = HelloAgentsLLM()` 报类型错误

### `@final` 是什么

来自 `typing` 模块（PEP 591），告诉类型检查器"禁止被继承/重写"。

```python
from typing import final

@final
class Planner:                    # 禁止子类继承
    def __init__(self):
        self.llm_client = ...    # ✅ 无需类型注解

class Planner:                    # 没有 @final，可能被继承
    def __init__(self):
        self.llm_client = ...    # ❌ reportUnannotatedClassAttribute
```

### 原理

Pyright 的逻辑：非 `@final` 类存在被继承的可能，子类可以覆盖属性为任意类型，因此必须在父类中显式声明属性类型，否则类型检查器无法推断子类的属性类型。

```python
class Planner:                            # 没有 @final
    def __init__(self):
        self.llm_client = client          # ❌ 子类可能覆盖成其他类型

class MyPlanner(Planner):
    def __init__(self):
        self.llm_client = "oops"          # 父类没注解，类型检查器无法发现不一致
```

### 修复

```python
# 方式一：加类型注解
self.llm_client: HelloAgentsLLM = llm_client

# 方式二：如果确定不会被继承，加 @final
@final
class Planner:
    def __init__(self):
        self.llm_client = llm_client      # ✅ 无需注解
```

### `@final` 也可修饰方法

```python
class Base:
    @final
    def connect(self) -> None: ...        # 子类不能 override

class Child(Base):
    def connect(self) -> None: ...        # ❌ 类型错误
```

> `@final` 是给类型检查器看的静态约束，运行时不强制。Python 的动态特性仍然允许覆盖，但类型检查器会报错。

---

## 12. `reportPossiblyUnboundVariable`：变量可能未绑定

> 来源：`exector.py` 第 58 行 — `final_answer = response_text` 报 `possibly unbound`

### 问题代码

```python
for i, step in enumerate(plan):
    response_text = self.llm_client.think(messages=messages) or ""

final_answer = response_text   # ❌ plan 为空列表时，循环从未执行，response_text 不存在
```

### 根因

类型检查器发现 `response_text` 只在 `for` 循环体内赋值。如果 `plan` 是空列表，循环体一次都不执行，`response_text` 就从未被定义，后续使用会抛 `NameError`（运行时）和 `reportPossiblyUnboundVariable`（类型检查）。

### 修复

```python
response_text = ""               # ✅ 循环前初始化

for i, step in enumerate(plan):
    response_text = self.llm_client.think(messages=messages) or ""

final_answer = response_text      # ✅ 一定存在
```

---

## 13. `reportUnknownVariableType`：空容器无类型注解

> 来源：`memory.py` 第 27 行 — `trajectory_parts.append(...)` 报 `partially unknown`

### 问题代码

```python
trajectory_parts = []                     # ❌ 空列表，Pyright 推断为 list[Unknown]
for record in self.records:
    trajectory_parts.append(f"...")       # ❌ append 类型为 (object: Unknown, /) -> None
```

### 根因

Pyright 无法从空列表推断元素类型，将其标为 `list[Unknown]`。`Unknown` 是"尚未推断出来的类型"，与 `Any` 不同——`Unknown` 后续可以窄化，`Any` 不行。但在严格模式下，`Unknown` 会触发 `reportUnknownVariableType` 告警。

### 修复

```python
trajectory_parts: list[str] = []          # ✅ 显式注解
```

---

## 14. `dataclass`：自动生成样板方法的数据容器

> 来源：`TypedDict` vs `dataclass` 的对比讨论

### 没有 dataclass 之前

```python
class Person:
    def __init__(self, name: str, age: int):
        self.name = name
        self.age = age

    def __repr__(self):
        return f"Person(name={self.name!r}, age={self.age!r})"

    def __eq__(self, other):
        if not isinstance(other, Person):
            return False
        return self.name == other.name and self.age == other.age
```

一堆样板代码，只为了让一个简单的数据类能正常打印、比较。

### 有了 dataclass

```python
from dataclasses import dataclass

@dataclass
class Person:
    name: str
    age: int
```

一行 `@dataclass`，自动生成：`__init__`、`__repr__`、`__eq__`，以及可选的 `__hash__`、排序方法等。

```python
p1 = Person(name="Mylo", age=30)   # ✅ 自动生成的 __init__
print(p1)                           # ✅ Person(name='Mylo', age=30)
p2 = Person(name="Mylo", age=30)
print(p1 == p2)                     # ✅ True — 按值比较，不是按地址
```

### 常用参数

```python
@dataclass(frozen=True)      # 不可变（类似 namedtuple），字段赋值后不能改
class Config:
    host: str
    port: int = 8080

@dataclass(order=True)       # 自动生成 __lt__, __gt__ 等，支持排序
class Score:
    value: float
```

### 与 TypedDict 的选择

| 场景 | 用什么 |
|------|--------|
| JSON 解析、API 响应、配置字典 | `TypedDict`（运行时就是 dict，json 友好） |
| 有默认值、需要比较/排序、不可变、附加方法 | `dataclass`（运行时是类实例，功能更强） |
| 只想写类型给类型检查器看 | `TypedDict`（零运行时开销） |
| 需要 `obj.attr` 方式访问 + 自动生成方法 | `dataclass` |

---

## 15. `sys.path` 与模块导入机制

> 来源：`ModuleNotFoundError: No module named 'llm_client'` 的排查过程

### `sys.path` 是什么

Python 的模块搜索路径列表（`list[str]`），`import xxx` 时按顺序逐个目录查找包，**找到就停，找不到就 `ModuleNotFoundError`**。

```python
import sys
print(sys.path)
# ['', '/usr/lib/python3.13', '/usr/lib/python3.13/site-packages', ...]
```

### 脚本方式 vs 模块方式

Python 初始化 `sys.path` 的规则：

| 运行方式 | `sys.path` 起点 | 示例 |
|---------|----------------|------|
| `python path/to/script.py` | **脚本文件所在目录** | `sys.path` = `[".../path/to/", ...]` |
| `python -m package.module` | **当前工作目录（CWD）** | `sys.path` = `[".../cwd/", ...]` |

这就是为什么：

```bash
# ❌ 脚本方式 — sys.path = "src/plan_solve_agent/"，找不到 src/llm_client/
uv run src/plan_solve_agent/agent.py

# ✅ 模块方式 — sys.path = "src/"，能找 llm_client
cd src && uv run python -m plan_solve_agent.agent
```

### `__init__.py` 的作用

让目录被识别为**包**（package），是 `from xxx import ...` 的必要条件。但**不解决 `sys.path` 问题**——Python 不会因为你有 `__init__.py` 就自动把父目录加入搜索路径。

```
src/                          ← 这个目录不在 sys.path，Python 看不到它
├── llm_client/
│   ├── __init__.py           ← 让 llm_client 成为包（✅ 但没 path 也用不上）
│   └── main.py
└── plan_solve_agent/         ← 只有这个目录在 sys.path
    ├── __init__.py
    └── agent.py
```

> 核心：`__init__.py` 把目录变成包，`sys.path` / `PYTHONPATH` 告诉 Python 去哪里找包。两者缺一不可。

### 实际项目中的解决方案

成熟项目用 `pyproject.toml` + 构建工具，不需要手动 `cd` 或设置 `PYTHONPATH`：

```toml
[project.scripts]
my-agent = "plan_solve_agent.agent:main"
```

然后 `uv run my-agent` 一键启动，`src/` 自动在路径上。

---

## 16. `super()`：父类方法调用与 MRO

> 来源：`__init__` 中是否必须写 `super().__init__()` 的讨论

### `super()` 是什么

返回**父类的一个代理对象**，让你能调用父类的方法。

```python
class Animal:
    def __init__(self, name: str):
        self.name = name                          # 父类有自己的初始化逻辑

class Dog(Animal):
    def __init__(self, name: str, breed: str):
        super().__init__(name)                    # 调用父类 __init__，设置 self.name
        self.breed = breed                       # 子类自己的扩展

dog = Dog("旺财", "金毛")
print(dog.name)   # ✅ "旺财" — 不调 super().__init__ 的话，这里就报 AttributeError
```

**调用链**：`Dog()` → `Dog.__init__` → `super().__init__` → `Animal.__init__`

### 是否必须写？

| 场景 | 需要 `super().__init__()`？ |
|------|---------------------------|
| 直接继承 `object`（没有自定义父类） | ❌ 不需要，`object.__init__` 什么都不做 |
| 继承有自定义 `__init__` 的父类 | ✅ 需要，否则父类初始化被跳过 |
| 多重继承 | ✅ 必须，`super()` 按 MRO 保证完整调用链 |

### 多重继承中的 MRO

```python
class A:
    def __init__(self):
        print("A init")

class B(A):
    def __init__(self):
        super().__init__()              # 按 MRO 找到下一个
        print("B init")

class C(A):
    def __init__(self):
        super().__init__()
        print("C init")

class D(B, C):                          # 多重继承
    def __init__(self):
        super().__init__()              # 按 MRO: D → B → C → A
        print("D init")

D()  # 输出：A init → C init → B init → D init
```

`super()` 在多重继承中按 **MRO（Method Resolution Order）** 顺序依次调用，保证每个父类只被调用一次。

---

## 17. `enumerate` 与 `reversed`：惰性迭代器

> 来源：`exector.py` 中的 `for i, step in enumerate(plan)` 和 `memory.py` 中的 `reversed(self.records)`

### `enumerate(iterable, start=0)`

遍历时同时给出索引和元素，返回 `(index, value)` 元组的惰性迭代器：

```python
items = ["a", "b", "c"]

# ❌ 手动维护索引
for i in range(len(items)):
    print(i, items[i])

# ✅ 用 enumerate
for i, item in enumerate(items, start=1):
    print(i, item)          # 1 a, 2 b, 3 c
```

本质是一个惰性迭代器工厂函数，每次 `__next__()` 时同时返回自增计数器和原始元素：

```python
def my_enumerate(iterable, start=0):
    count = start
    for item in iterable:
        yield count, item
        count += 1
```

### `reversed(sequence)`

返回反向迭代器，惰性、不拷贝，O(1) 内存：

```python
# ❌ 切片创建新列表，O(n) 内存
for record in records[::-1]:
    ...

# ✅ reversed — 惰性、不拷贝
for record in reversed(records):
    ...
```

适用场景：需要从后往前搜索，找到第一个匹配项就返回（如 `get_last_execution` 中找最近的 `execution` 记录）。

---

## 18. 可迭代对象（Iterable）与迭代协议

> 来源：`enumerate` 之后对可迭代对象的系统性讨论

### 定义

实现了 `__iter__()` 方法的对象，可用于 `for ... in` 循环。

### 完整分类

| 类别 | 示例 | 特点 |
|------|------|------|
| 序列 | `list`, `tuple`, `str`, `bytes`, `bytearray`, `range` | 有序，支持索引 |
| 集合 | `set`, `frozenset` | 无序，不重复 |
| 映射 | `dict`（迭代 key）、`.values()`、`.items()` | 键值对 |
| 惰性迭代器 | 生成器、`map`, `filter`, `zip`, `enumerate`, `reversed` | 惰性，O(1) 内存 |
| 文件对象 | `open("file.txt")` | 逐行迭代，惰性读取 |
| 标准库 | `itertools`, `csv.reader`, `Path.iterdir()`, `os.walk()` | 各种场景 |

### 迭代协议

```python
for x in obj:
    ...

# 等价于：
iterator = iter(obj)          # 调用 obj.__iter__()，获取迭代器
while True:
    try:
        x = next(iterator)    # 调用 iterator.__next__()，逐个取值
    except StopIteration:     # 迭代器耗尽，循环结束
        break
```

### 可迭代对象 ≠ 迭代器

```python
lst = [1, 2, 3]           # 可迭代对象，不是迭代器
it = iter(lst)             # 迭代器，只能消费一次

list(it)                   # [1, 2, 3]
list(it)                   # [] — 已耗尽
list(iter(lst))            # [1, 2, 3] — 重新获取迭代器，又是新的
```

| | 可迭代对象 | 迭代器 |
|---|---|---|
| 实现 | `__iter__()` | `__iter__()` + `__next__()` |
| 可重复遍历 | ✅ 每次 `iter()` 返回新迭代器 | ❌ 只能消费一次 |
| 例子 | `list`, `dict`, `str` | 生成器、文件对象 |

---

## 19. 字典常用 API

> 来源：`memory.py` 中多处字典操作的系统性汇总

### 基础操作

```python
d = {"name": "Mylo", "age": 30}

# 增 / 改
d["city"] = "Beijing"          # 新增 key
d["age"] = 31                  # 修改已有 key
d.setdefault("level", 1)       # 如果 key 不存在才设置，返回最终值

# 删
del d["city"]                  # 删除 key，key 不存在抛 KeyError
d.pop("age")                   # 删除并返回 value，key 不存在抛 KeyError
d.pop("age", 0)                # key 不存在返回默认值 0，不抛异常
d.popitem()                    # 删除并返回最后一对 (key, value)（3.7+ LIFO）
d.clear()                      # 清空

# 查
d["name"]                      # key 不存在抛 KeyError
d.get("name")                  # key 不存在返回 None
d.get("name", "unknown")       # key 不存在返回默认值
```

### 合并与更新

```python
d1 = {"a": 1, "b": 2}
d2 = {"b": 3, "c": 4}

d1.update(d2)                  # 原地合并，d2 覆盖同 key 值
d3 = d1 | d2                   # 新字典合并（Python 3.9+），d2 覆盖
d1 |= d2                       # 原地 |= 合并（Python 3.9+），等价于 update
```

### 遍历

```python
for key in d:                  # 默认遍历 key
for key in d.keys():           # 同上，显式
for value in d.values():       # 遍历 value
for key, value in d.items():   # 遍历 (key, value) ← 最常用
```

### 字典推导式

```python
{v: k for k, v in d.items()}                        # 翻转键值
{k: v for k, v in d.items() if v > 10}              # 过滤
dict(zip(["a", "b"], [1, 2]))                       # 从两个列表构造
```

### 字典视图（动态反映原字典）

```python
d = {"a": 1, "b": 2}
keys = d.keys()                # 视图对象，不是独立列表
d["c"] = 3                     # 修改原字典
print(keys)                    # dict_keys(['a', 'b', 'c']) — 自动反映变化！

# 视图支持集合操作
d1.keys() & d2.keys()          # 交集
d1.keys() - d2.keys()          # 差集
d1.keys() | d2.keys()          # 并集
```

### ⚠️ `fromkeys` 陷阱

```python
d.fromkeys(["a", "b"], 0)       # ✅ 用同一默认值批量创建
d.fromkeys(["a", "b"], [])      # ❌ 两个 key 共享同一个列表对象！
```

---

## 20. `ast.literal_eval`：安全解析字面量

> 来源：`planner.py` 第 49 行 — `import ast` 缺失导致 `NameError`

### 作用

安全地解析 Python 字面量表达式（字符串、数字、列表、字典、元组、布尔值、`None`），只解析数据，不执行任何代码。

```python
import ast

ast.literal_eval("['步骤1', '步骤2', '步骤3']")  # ✅ ['步骤1', '步骤2', '步骤3']
ast.literal_eval("1 + 1")                        # ❌ ValueError — 不是字面量
ast.literal_eval("__import__('os').system('ls')") # ❌ ValueError — 拒绝执行代码
```

### 与 `eval` 的区别

| | `eval` | `ast.literal_eval` |
|---|---|---|
| 可执行任意代码 | ✅（危险） | ❌ 只解析字面量 |
| 适用场景 | 永远不要对不可信输入使用 | 安全解析配置、LLM 输出等 |
| 性能 | 直接执行 | 先解析 AST 再求值，稍慢 |

### 常见错误

```python
# ❌ NameError: name 'ast' is not defined
plan = ast.literal_eval(plan_str)

# ✅ 顶部加 import ast
import ast
plan = ast.literal_eval(plan_str)
```

### 类型问题

`ast.literal_eval` 返回类型为 `Any`（因为可以返回任何字面量类型），严格模式下会触发 `reportAny`。修复方式：

```python
raw: object = ast.literal_eval(plan_str)   # 用 object 替代 Any
if isinstance(raw, list):
    return [str(item) for item in raw]     # 显式转换为 list[str]
return []
```
