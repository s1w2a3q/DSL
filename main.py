import tkinter as tk
from parser import DSLParser, ExpressDataParser
from gui import ChatGUI

def start_main_gui():
    """启动主GUI窗口"""
    root = tk.Tk()
    # 初始化DSL解析器和快递数据解析器
    dsl_parser = DSLParser("express.txt")
    express_parser = ExpressDataParser("stuff.txt")
    # 创建ChatGUI实例
    app = ChatGUI(root, "主会话", dsl_parser, express_parser)
    root.mainloop()

# main.py 新增参数处理
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--thread-name", default="主会话", help="窗口名称")
    args = parser.parse_args()

    root = tk.Tk()
    dsl_parser = DSLParser("express.txt")
    express_parser = ExpressDataParser("stuff.txt")
    app = ChatGUI(root, args.thread_name, dsl_parser, express_parser)
    root.mainloop()