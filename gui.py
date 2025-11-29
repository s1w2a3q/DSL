import tkinter as tk
from tkinter import scrolledtext, ttk, messagebox
import sys
import argparse
import time
import threading
from interpreter import ResponseInterpreter, ConversationMode
from parser import DSLParser, ExpressDataParser
from intent_classifier import IntentClassifier

# 全局线程锁（保护共享资源：解析器/文件读写）
GLOBAL_LOCK = threading.Lock()
# 窗口计数器（确保子窗口名称唯一）
WINDOW_COUNTER = 1

class ChatGUI:
    def __init__(self, root, thread_name: str, dsl_parser: DSLParser, express_parser: ExpressDataParser, is_main: bool = True):
        self.root = root
        self.is_main = is_main  # 是否为主窗口（主窗口是tk.Tk()，子窗口是tk.Toplevel()）
        self.thread_name = thread_name
        
        # 窗口基础配置
        self.root.title(f"淘宝客服系统 - {thread_name}")
        self.root.geometry("800x600")
        self.root.minsize(600, 500)
        
        # 共享资源（带全局锁保护）
        self.dsl_parser = dsl_parser
        self.express_parser = express_parser
        
        # 独立组件配置
        self.SPARKAI_CONFIG = {
            'url': 'wss://spark-api.xf-yun.com/v3.5/chat',
            'app_id': 'b2102e70',
            'api_secret': 'ZWFlNDFhZDY3NGUyYjFlZWE2NzAwOWZl',
            'api_key': 'e1fd327a593220e86b8d0135d2874b3c',
            'domain': 'generalv3.5'
        }
        # 意图分类器/解释器传入线程锁，保障并发安全
        self.intent_classifier = IntentClassifier(self.dsl_parser, self.SPARKAI_CONFIG)
        self.interpreter = ResponseInterpreter(self.dsl_parser, self.express_parser)
        
        # 初始化界面
        self.create_widgets()
        self.bind_events()
        self.display_system_message(
            "淘宝客服系统已启动\n1. 请输入用户名登录（支持stuff.txt中任意账号）\n2. 点击「新建用户窗口」可开启独立会话\n💡 多线程模式，各窗口独立处理请求"
        )

    def create_widgets(self):
        """创建所有GUI组件（主线程执行）"""
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 顶部操作栏
        top_bar = ttk.Frame(main_frame)
        top_bar.pack(fill=tk.X, pady=(0, 5))
        self.new_window_btn = ttk.Button(
            top_bar, 
            text="新建用户窗口", 
            command=self.create_new_window
        )
        self.new_window_btn.pack(side=tk.RIGHT)
        
        # 聊天历史区域
        history_frame = ttk.LabelFrame(main_frame, text="聊天记录")
        history_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        self.chat_history = scrolledtext.ScrolledText(
            history_frame, 
            wrap=tk.WORD, 
            font=('SimHei', 10),
            bg="#f0f0f0",
            relief=tk.FLAT
        )
        self.chat_history.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.chat_history.config(state=tk.DISABLED)
        
        # 输入区域
        input_frame = ttk.Frame(main_frame)
        input_frame.pack(fill=tk.X, pady=(0, 10))
        self.user_input = scrolledtext.ScrolledText(
            input_frame, 
            wrap=tk.WORD, 
            font=('SimHei', 10),
            height=3
        )
        self.user_input.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.send_button = ttk.Button(
            input_frame, 
            text="发送", 
            command=self.send_message
        )
        self.send_button.pack(side=tk.RIGHT, padx=(0, 5))
        
        # 状态栏
        self.status_bar = ttk.Label(
            self.root, 
            text="未登录 | 多线程模式运行", 
            relief=tk.SUNKEN, 
            anchor=tk.W
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def bind_events(self):
        """绑定键盘/窗口事件（主线程执行）"""
        # 回车发送：阻止默认换行
        def on_enter(event):
            if self.user_input['state'] == tk.NORMAL:
                self.send_message()
                return "break"  # 阻止ScrolledText默认插入换行
        self.user_input.bind("<Return>", on_enter)
        
        # 窗口关闭逻辑：主窗口关闭退出所有，子窗口仅销毁自身
        if self.is_main:
            self.root.protocol("WM_DELETE_WINDOW", self.on_main_closing)
        else:
            self.root.protocol("WM_DELETE_WINDOW", self.on_sub_closing)

    def create_new_window(self):
        """新建多线程子窗口（核心修正：主线程创建Toplevel，业务逻辑放子线程）"""
        global WINDOW_COUNTER
        WINDOW_COUNTER += 1
        new_window_name = f"会话-{WINDOW_COUNTER}"
        
        # 关键：主线程创建Toplevel（依附于主Tk的主循环，避免UI崩溃）
        sub_root = tk.Toplevel(self.root)
        # 创建子窗口实例（共享解析器，带线程锁）
        sub_app = ChatGUI(
            root=sub_root,
            thread_name=new_window_name,
            dsl_parser=self.dsl_parser,
            express_parser=self.express_parser,
            is_main=False  # 标记为子窗口
        )
        
        self.display_system_message(f"✅ 已新建「{new_window_name}」窗口\n💡 多线程模式，各窗口独立处理请求，关闭主窗口将退出所有")

    def display_message(self, sender, message, is_user=False):
        """显示聊天消息（强制主线程执行UI操作）"""
        def _safe_update():
            self.chat_history.config(state=tk.NORMAL)
            if is_user:
                self.chat_history.tag_config("user", foreground="#FFFFFF", background="#0D043E", justify="right")
                self.chat_history.insert(tk.END, f"{sender}: {message}\n\n", "user")
            else:
                if sender == "人工客服USTD":
                    self.chat_history.tag_config("human_service", foreground="#000000", background="#FFC107", justify="left")
                    self.chat_history.insert(tk.END, f"{sender}: {message}\n\n", "human_service")
                else:
                    self.chat_history.tag_config("support", foreground="#000000", background="#E5E5EA", justify="left")
                    self.chat_history.insert(tk.END, f"{sender}: {message}\n\n", "support")
            self.chat_history.config(state=tk.DISABLED)
            self.chat_history.see(tk.END)
        
        # 确保UI更新在主线程执行（无论调用方是哪个线程）
        if threading.current_thread() is threading.main_thread():
            _safe_update()
        else:
            self.root.after(0, _safe_update)

    def display_system_message(self, message):
        """显示系统提示消息（主线程执行）"""
        def _safe_update():
            self.chat_history.config(state=tk.NORMAL)
            self.chat_history.tag_config("system", foreground="#808080", justify="center", font=('SimHei', 9))
            self.chat_history.insert(tk.END, f"{message}\n\n", "system")
            self.chat_history.config(state=tk.DISABLED)
            self.chat_history.see(tk.END)
        self.root.after(0, _safe_update)

    def _disable_input(self):
        """禁用输入组件（主线程执行）"""
        self.root.after(0, lambda: self.user_input.config(state=tk.DISABLED))
        self.root.after(0, lambda: self.send_button.config(state=tk.DISABLED))
        self.root.after(0, lambda: self.status_bar.config(text="正在处理..."))

    def _enable_input(self):
        """启用输入组件（主线程执行）"""
        user_status = self.interpreter.current_user or "未登录"
        admin_tag = " [管理员]" if self.interpreter.admin_mode else ""
        mode_tag = f" | 模式: {self.interpreter.current_mode.value}" if self.interpreter.current_mode != ConversationMode.DEFAULT else ""
        
        self.root.after(0, lambda: self.user_input.config(state=tk.NORMAL))
        self.root.after(0, lambda: self.send_button.config(state=tk.NORMAL))
        self.root.after(0, lambda: self.user_input.focus_set())
        self.root.after(0, lambda: self.user_input.mark_set(tk.INSERT, "1.0"))  # 强制光标到开头
        self.root.after(0, lambda: self.status_bar.config(
            text=f"当前用户: {user_status}{admin_tag}{mode_tag} | 多线程模式运行"
        ))

    def send_message(self):
        """发送用户消息（彻底解决换行问题）"""
        # 1. 清理输入：去掉末尾换行+首尾空白
        user_input = self.user_input.get("1.0", tk.END).rstrip('\n').strip()
        if not user_input:
            return
        
        # 2. 彻底清空输入框
        self.user_input.delete("1.0", tk.END)
        self.user_input.mark_set(tk.INSERT, "1.0")
        self.user_input.update()
        
        # 3. 禁用输入，显示用户消息
        self._disable_input()
        self.display_message("您", user_input, is_user=True)
        
        # 4. 子线程处理业务逻辑（避免阻塞UI）
        t = threading.Thread(target=self.process_message, args=(user_input,), daemon=True)
        t.start()

    def show_human_service_dialog(self, user_input):
        """转人工模式弹窗（主线程创建）"""
        def _safe_create():
            dialog = tk.Toplevel(self.root)
            dialog.title("人工客服响应 - USTD")
            dialog.geometry("550x380")
            dialog.resizable(False, False)
            dialog.transient(self.root)
            dialog.grab_set()
            
            ttk.Label(dialog, text="用户当前输入：", font=('SimHei', 10, 'bold')).pack(padx=20, pady=(15, 5), anchor=tk.W)
            user_input_label = ttk.Label(
                dialog, 
                text=user_input, 
                wraplength=500, 
                font=('SimHei', 10),
                relief=tk.SUNKEN,
                padding=10
            )
            user_input_label.pack(padx=20, pady=5, fill=tk.X)
            
            ttk.Label(dialog, text="人工客服回答：", font=('SimHei', 10, 'bold')).pack(padx=20, pady=(15, 5), anchor=tk.W)
            human_answer_input = scrolledtext.ScrolledText(
                dialog, 
                wrap=tk.WORD, 
                font=('SimHei', 10),
                height=8,
                relief=tk.SUNKEN
            )
            human_answer_input.pack(padx=20, pady=5, fill=tk.X)
            human_answer_input.insert(tk.END, "请输入人工客服需要回复的内容...")
            
            def clear_placeholder(event):
                current_text = human_answer_input.get("1.0", tk.END).rstrip('\n').strip()
                if current_text == "请输入人工客服需要回复的内容...":
                    human_answer_input.delete("1.0", tk.END)
                    human_answer_input.mark_set(tk.INSERT, "1.0")
            human_answer_input.bind("<FocusIn>", clear_placeholder)
            
            def send_human_answer():
                human_answer = human_answer_input.get("1.0", tk.END).rstrip('\n').strip()
                if not human_answer:
                    messagebox.showwarning("输入提示", "请输入人工客服的回复内容后再发送！")
                    return
                self.display_message("人工客服USTD", human_answer)
                dialog.destroy()
                self._enable_input()
            
            def reset_human_mode():
                self.interpreter.reset_conversation()
                dialog.destroy()
                self._enable_input()
                current_mode = self.interpreter.current_mode.value
                self.display_system_message(f"已退出人工客服模式，回到{current_mode}状态")
                self.root.after(0, lambda: self.status_bar.config(
                    text=f"当前用户: {self.interpreter.current_user or '未登录'} | 模式: {current_mode} | 多线程模式运行"
                ))
            
            btn_frame = ttk.Frame(dialog)
            btn_frame.pack(pady=15)
            
            reset_btn = ttk.Button(btn_frame, text="重置模式（退出人工）", command=reset_human_mode)
            reset_btn.pack(side=tk.LEFT, padx=10)
            
            send_btn = ttk.Button(btn_frame, text="发送回复", command=send_human_answer)
            send_btn.pack(side=tk.LEFT, padx=10)
            
            cancel_btn = ttk.Button(btn_frame, text="取消", command=lambda: (dialog.destroy(), self._enable_input()))
            cancel_btn.pack(side=tk.LEFT, padx=10)
            
            # 回车发送人工回复（阻止默认换行）
            def human_on_enter(event):
                send_human_answer()
                return "break"
            human_answer_input.bind("<Return>", human_on_enter)
            dialog.protocol("WM_DELETE_WINDOW", lambda: (dialog.destroy(), self._enable_input()))
        
        # 确保弹窗在主线程创建
        self.root.after(0, _safe_create)

    def process_message(self, user_input):
        """处理用户消息（子线程执行，带锁保护共享资源）"""
        with GLOBAL_LOCK:  # 加锁防止多线程并发修改共享数据
            try:
                if self.interpreter.current_mode == ConversationMode.HUMAN_SERVICE:
                    self.show_human_service_dialog(user_input)
                    return
                
                # 处理密码验证/普通消息
                if self.interpreter.pending_password_verification:
                    response = self.interpreter.process_user_message(user_input)
                else:
                    express_data = {
                        'user_express_data': self.express_parser.get_user_express_data(),
                        'available_users': self.express_parser.get_available_users()
                    }
                    intent = self.intent_classifier.classify_intent(
                        user_input, 
                        self.interpreter.admin_mode, 
                        self.interpreter.current_user, 
                        express_data
                    )
                    response = self.interpreter.process_user_message(user_input, intent)
                
                # 处理退出状态
                if self.interpreter.should_exit:
                    self.display_system_message("⚠️ 密码连续错误，即将退出登录")
                    self.root.after(1000, self.root.destroy)
                    return
                
                # 显示响应（主线程执行）
                self.display_message("客服", response)
            
            except Exception as e:
                error_msg = f"系统处理错误: {str(e)}"
                self.display_system_message(error_msg)
                self.display_message("客服", self.dsl_parser.get_default_response())
            finally:
                if not self.interpreter.should_exit:
                    self._enable_input()

    def on_main_closing(self):
        """主窗口关闭逻辑：退出所有窗口"""
        if messagebox.askokcancel("退出确认", "确定要关闭所有客服窗口吗？"):
            self.root.quit()  # 退出主循环，关闭所有Toplevel子窗口

    def on_sub_closing(self):
        """子窗口关闭逻辑：仅销毁自身"""
        self.root.destroy()

    def on_closing(self):
        """兼容旧逻辑（兜底）"""
        if self.interpreter.current_user:
            goodbye = self.interpreter.get_response_text("prompt_thank_you_goodbye")
            self.display_message("客服", goodbye)
        self.root.after(1000, self.root.destroy)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--thread-name", default="主会话", help="窗口名称")
    args = parser.parse_args()

    # 主线程初始化解析器（全局唯一）
    root = tk.Tk()
    dsl_parser = DSLParser("express.txt")
    express_parser = ExpressDataParser("stuff.txt")
    
    # 启动主窗口
    app = ChatGUI(
        root=root,
        thread_name=args.thread_name,
        dsl_parser=dsl_parser,
        express_parser=express_parser,
        is_main=True  # 标记为主窗口
    )
    root.mainloop()