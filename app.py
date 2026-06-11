import os

# 加载环境变量
from dotenv import load_dotenv
load_dotenv()

# 导入模块
from agent.core import Agent
from config import config
from services.web_search import InterviewTools
from utils.logger_handle import logger


def main():
    try:
        logger.info("启动面试Agent应用")
        
        interview_tools = InterviewTools()
        tool_names = interview_tools.get_tool_names()
        logger.info(f"可用的面试工具：{tool_names}")
        
        agent = Agent()
        logger.info(f"已创建代理：{agent}")
        
        test_message = "Hello, I need help preparing for a technical interview. Can you provide some interview questions?"
        logger.info(f"发送测试消息：{test_message}")
        
        # 使用流式输出到控制台（不记录到日志中）
        print("\n=== 流式代理响应 ===")
        def console_stream_callback(chunk):
            # 以实时方式打印每个chunk，仅输出到控制台，不记录到日志
            print(chunk, end='', flush=True)
        
        response = agent.generate_response(test_message, stream_callback=console_stream_callback)
        print("\n")
        logger.info(f"代理对话摘要：{agent.get_conversation_summary()}")
        
        interview_tools.execute_tool("process_interview_text", text="This is a sample interview response text for processing.", analysis_type="summary")
        
        logger.info("面试Agent应用成功完成")
        
    except Exception as e:
        logger.error(f"发生错误：{e}")
        raise


if __name__ == "__main__":
    main()
