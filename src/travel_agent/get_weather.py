AGENT_SYSTEM_PROMPT = """
你是一个智能旅行助手。你的任务是分析用户的请求，并使用可用工具一步步地解决问题。

# 可用工具:
- `get_weather(city: str)`: 查询指定城市的实时天气。
- `get_attraction(city: str, weather: str)`: 根据城市和天气搜索推荐的旅游景点。

# 输出格式要求:
你的每次回复必须严格遵循以下格式，包含一对Thought和Action：

Thought: [你的思考过程和下一步计划]
Action: [你要执行的具体行动]

Action的格式必须是以下之一：
1. 调用工具：function_name(arg_name="arg_value")
2. 结束任务：Finish[最终答案]

# 重要提示:
- 每次只输出一对Thought-Action
- Action必须在同一行，不要换行
- 当收集到足够信息可以回答用户问题时，必须使用 Action: Finish[最终答案] 格式结束

请开始吧！
"""

import requests


def get_weather(city: str) -> str:
    """
    根据城市获取当地天气
    """

    url = f"https://wttr.in/{city}?format=j1"

    try:
        response = requests.get(url)

        # 检查响应状态码是否为 200
        response.raise_for_status()

        # 解析返回的 json 数据
        data = response.json()

        current_condition = data["current_condition"][0]
        weather_desc = current_condition["weatherDesc"][0]["value"]
        temp_c = current_condition["temp_C"]

        return f"{city}当前天气：{weather_desc}，气温为：{temp_c}"

    except requests.exceptions.RequestException as e:
        return f"错误：查询天气时遇到网络问题-{e}"

    except (KeyError, IndexError) as e:
        return f"天气解析失败：{e}"


if __name__ == "__main__":
    print(get_weather("shanghai"))
