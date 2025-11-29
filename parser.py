from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

import sys
import msvcrt
# DSL语法树数据结构（遵循课件设计）
@dataclass
class Item:
    type: str  # "string" 或 "var"
    value: str

@dataclass
class Expression:
    items: List[Item]

@dataclass
class Listen:
    begin_timer: int
    end_timer: int

@dataclass
class Step:
    step_id: str
    speak: Optional[Expression] = None
    listen: Optional[Listen] = None
    branches: Dict[str, str] = None
    silence: Optional[str] = None
    default: Optional[str] = None
    is_exit: bool = False

@dataclass
class Script:
    steps: Dict[str, Step]
    var_names: List[str]
    entry_step: str = "response_welcome"

class DSLParser:
    """DSL文件解析器（添加调试输出）"""
    def __init__(self, dsl_file_path: str = "express.txt"):
        self.dsl_file_path = dsl_file_path
        self.script = Script(steps={}, var_names=[])
        self._current_step: Optional[Step] = None
        self._load_dsl_script()
        # 调试：打印加载的Step和变量
        print(f"\n=== DSL加载调试 ===")
        print(f"加载Step数量: {len(self.script.steps)}")
        print(f"识别的变量列表: {self.script.var_names}")
        print(f"===================\n")

    def _load_dsl_script(self):
        """加载并解析DSL脚本"""
        try:
            with open(self.dsl_file_path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    self._parse_line(line, line_num)
        except FileNotFoundError:
            print(f"错误: 找不到DSL文件 {self.dsl_file_path}")
        except Exception as e:
            print(f"错误: 加载DSL文件时出错: {e}")

    def _parse_line(self, line: str, line_num: int):
        """解析单行DSL指令"""
        tokens = self._tokenize(line)
        if not tokens:
            return
        
        cmd = tokens[0]
        if cmd == "Step":
            self._process_step(tokens[1:], line_num)
        elif cmd == "Speak":
            self._process_speak(tokens[1:], line_num)
        elif cmd == "Listen":
            self._process_listen(tokens[1:], line_num)
        elif cmd == "Branch":
            self._process_branch(tokens[1:], line_num)
        elif cmd == "Silence":
            self._process_silence(tokens[1:], line_num)
        elif cmd == "Default":
            self._process_default(tokens[1:], line_num)
        elif cmd == "Exit":
            self._process_exit(line_num)
        else:
            print(f"警告: 第{line_num}行未知指令: {cmd}")

    def _tokenize(self, line: str) -> List[str]:
        """词法分析：将行分割为token"""
        tokens = []
        current_token = ""
        in_quote = False
        
        for char in line:
            if char == '"' and not in_quote:
                in_quote = True
                continue
            elif char == '"' and in_quote:
                in_quote = False
                if current_token:
                    tokens.append(current_token)
                    current_token = ""
                continue
            
            if in_quote:
                current_token += char
            else:
                if char.isspace():
                    if current_token:
                        tokens.append(current_token)
                        current_token = ""
                else:
                    current_token += char
        
        if current_token:
            tokens.append(current_token)
        
        # 过滤注释
        return [t for t in tokens if not t.startswith('#')]

    def _process_step(self, tokens: List[str], line_num: int):
        """处理Step指令"""
        if not tokens:
            print(f"警告: 第{line_num}行Step缺少ID")
            return
        
        step_id = tokens[0]
        self._current_step = Step(step_id=step_id, branches={})
        self.script.steps[step_id] = self._current_step
        # 调试：打印加载的Step
        #print(f"[DSL解析] 加载Step: {step_id}")
        
        # 第一个Step作为默认入口
        if len(self.script.steps) == 1:
            self.script.entry_step = step_id

    def _process_speak(self, tokens: List[str], line_num: int):
        """处理Speak指令（添加变量解析调试）"""
        if not self._current_step:
            print(f"警告: 第{line_num}行Speak未在Step内")
            return
        
        if not tokens:
            print(f"警告: 第{line_num}行Speak缺少内容")
            return
        
        # 解析表达式（支持字符串和变量$var）
        expression = Expression(items=[])
        full_text = " ".join(tokens)  # 拼接所有token为完整文本
        i = 0
        n = len(full_text)
        
        while i < n:
            if full_text[i] == '$':
                # 识别$开头的变量
                i += 1
                var_name = ""
                # 收集变量名（字母、数字、下划线）
                while i < n and (full_text[i].isalnum() or full_text[i] == '_'):
                    var_name += full_text[i]
                    i += 1
                if var_name:
                    expression.items.append(Item(type="var", value=var_name))
                    if var_name not in self.script.var_names:
                        self.script.var_names.append(var_name)
                    # 调试：打印识别到的变量
                    #print(f"[DSL解析] Step[{self._current_step.step_id}] 识别变量: ${var_name}")
            else:
                # 收集普通字符串
                text = ""
                while i < n and full_text[i] != '$':
                    text += full_text[i]
                    i += 1
                if text:
                    expression.items.append(Item(type="string", value=text))
        
        self._current_step.speak = expression
        # 调试：打印解析后的表达式结构
        expr_str = " + ".join([f"{'var' if item.type == 'var' else 'str'}({item.value})" for item in expression.items])
        #print(f"[DSL解析] Step[{self._current_step.step_id}] Speak表达式: {expr_str}")

    def _process_listen(self, tokens: List[str], line_num: int):
        """处理Listen指令"""
        if not self._current_step:
            print(f"警告: 第{line_num}行Listen未在Step内")
            return
        
        if len(tokens) != 2:
            print(f"警告: 第{line_num}行Listen参数错误（需2个整数）")
            return
        
        try:
            begin_timer = int(tokens[0])
            end_timer = int(tokens[1])
            self._current_step.listen = Listen(begin_timer=begin_timer, end_timer=end_timer)
        except ValueError:
            print(f"警告: 第{line_num}行Listen参数不是整数")

    def _process_branch(self, tokens: List[str], line_num: int):
        """处理Branch指令"""
        if not self._current_step:
            print(f"警告: 第{line_num}行Branch未在Step内")
            return
        
        if len(tokens) != 2:
            print(f"警告: 第{line_num}行Branch参数错误（需2个参数）")
            return
        
        answer = tokens[0]
        next_step_id = tokens[1]
        self._current_step.branches[answer] = next_step_id

    def _process_silence(self, tokens: List[str], line_num: int):
        """处理Silence指令"""
        if not self._current_step:
            print(f"警告: 第{line_num}行Silence未在Step内")
            return
        
        if not tokens:
            print(f"警告: 第{line_num}行Silence缺少目标Step")
            return
        
        self._current_step.silence = tokens[0]

    def _process_default(self, tokens: List[str], line_num: int):
        """处理Default指令"""
        if not self._current_step:
            print(f"警告: 第{line_num}行Default未在Step内")
            return
        
        if not tokens:
            print(f"警告: 第{line_num}行Default缺少目标Step")
            return
        
        self._current_step.default = tokens[0]

    def _process_exit(self, line_num: int):
        """处理Exit指令"""
        if not self._current_step:
            print(f"警告: 第{line_num}行Exit未在Step内")
            return
        
        self._current_step.is_exit = True

    def get_step(self, step_id: str) -> Optional[Step]:
        """获取指定Step"""
        step = self.script.steps.get(step_id)
        if not step:
            print(f"[DSL获取] 未找到Step: {step_id}")
        return step

    def evaluate_expression(self, expression: Expression, context: Dict[str, str]) -> str:
        """计算表达式（增强调试）"""
        result = ""
        #print(f"\n=== 表达式替换调试 ===")
        #print(f"表达式items: {[f'{item.type}({item.value})' for item in expression.items]}")
        #print(f"提供的上下文: {context}")
        
        for item in expression.items:
            if item.type == "var":
                # 检查变量是否存在
                if item.value in context:
                    var_value = context[item.value]
                    result += var_value
                    print(f"✅ 变量${item.value} -> {var_value}")
                else:
                    # 变量不存在，保留原样并警告
                    result += f"${item.value}"
                    print(f"❌ 变量${item.value} 在上下文中未找到！")
            else:
                result += item.value
                print(f"📝 字符串 -> {item.value}")
        
        print(f"最终结果: {result}")
        print("====================\n")
        return result

    def get_system_prompt(self, is_admin: bool = False) -> str:
        """获取系统提示词（用于意图分类）"""
        step_id = "system_prompt_admin" if is_admin else "system_prompt_user"
        step = self.get_step(step_id)
        if step and step.speak:
            return self.evaluate_expression(step.speak, {})
        return ""

    def get_affirmative_words(self) -> List[str]:
        """获取肯定词列表"""
        step = self.get_step("affirmative_words")
        if step and step.speak:
            text = self.evaluate_expression(step.speak, {})
            return [item.strip() for item in text.split(',')]
        return ["是", "对的", "没错", "是的", "想", "要", "确认", "对", "好", "可以", "行", "中", "嗯"]

    def get_negative_words(self) -> List[str]:
        """获取否定词列表"""
        step = self.get_step("negative_words")
        if step and step.speak:
            text = self.evaluate_expression(step.speak, {})
            return [item.strip() for item in text.split(',')]
        return ["不", "不是", "不对", "不想", "不要", "否定", "错", "别", "没有", "否", "不用"]

    def get_default_response(self) -> str:
        """获取默认响应"""
        step = self.get_step("default_response")
        if step and step.speak:
            return self.evaluate_expression(step.speak, {})
        return "抱歉，我没有理解您的意思，请重新描述您的问题"

class ExpressDataParser:
    """快递数据文件解析器（保持原有功能）"""
    
    def __init__(self, express_file_path: str = "stuff.txt"):
        self.express_file_path = express_file_path
        self.user_express_data = {}
        self.admin_passwords = {}
        self.available_users = set()
        self._load_from_file()
    
    def _load_from_file(self):
        """从文件加载快递信息"""
        try:
            with open(self.express_file_path, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    parts = line.split(',')
                    if len(parts) < 4:
                        print(f"警告: 第{line_num}行格式错误: {line}")
                        continue
                    username = parts[0].strip()
                    tracking_number = parts[1].strip().upper()
                    location = parts[2].strip()
                    try:
                        days = int(parts[3].strip())
                    except ValueError:
                        print(f"警告: 第{line_num}行天数格式错误: {line}")
                        days = 0
                    pickup_code = parts[4].strip() if len(parts) > 4 and parts[4].strip() else None
                    if days == -1:
                        password = location
                        if username not in self.admin_passwords:
                            self.admin_passwords[username] = password
                    if username not in self.user_express_data:
                        self.user_express_data[username] = {}
                    self.user_express_data[username][tracking_number] = (location, days, pickup_code)
                    self.available_users.add(username)
            print(f"成功加载 {len(self.user_express_data)} 个用户的快递数据")
            print(f"可用用户: {', '.join(self.available_users)}")
            print(f"管理员账号: {list(self.admin_passwords.keys())}")
        except FileNotFoundError:
            print(f"错误: 找不到快递数据文件 {self.express_file_path}")
        except Exception as e:
            print(f"错误: 加载快递数据文件时出错: {e}")
    
    def save_to_file(self):
        """保存数据到文件（修复属性名 + 完善文件锁）"""
        # 关键修复：将 self.filename 改为 self.express_file_path
        with open(self.express_file_path, 'w', encoding='utf-8') as f:
            try:
                if sys.platform == 'win32':
                    # Windows系统文件锁
                    msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                else:
                    # 非Windows系统文件锁（Linux/Mac）
                    fcntl.flock(f, fcntl.LOCK_EX)
                
                # 写入用户快递数据
                for username, express_dict in self.user_express_data.items():
                    if not express_dict:
                        continue
                    # 注意：原有代码的写入格式与 stuff.txt 实际格式不一致，这里同步修复
                    for tracking_number, (location, days, pickup_code) in express_dict.items():
                        pickup_code_str = pickup_code if pickup_code else ""
                        # 按 stuff.txt 实际格式写入（无 [username] 分组，直接一行一条）
                        f.write(f"{username},{tracking_number},{location},{days},{pickup_code_str}\n")
                
                # 写入管理员密码（保持原有逻辑）
                f.write("\n[admin]\n")
                for admin_user, password in self.admin_passwords.items():
                    f.write(f"{admin_user},-1,{password},-1,-1\n")  # 符合 stuff.txt 管理员格式
                
            finally:
                # 解锁
                if sys.platform == 'win32':
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(f, fcntl.LOCK_UN)
    
    def get_user_express_data(self) -> Dict:
        """获取用户快递数据"""
        return self.user_express_data
    
    def get_admin_passwords(self) -> Dict:
        """获取管理员密码"""
        return self.admin_passwords
    
    def get_available_users(self) -> set:
        """获取可用用户列表"""
        return self.available_users
    
    def get_tracking_number_owner(self, tracking_number: str) -> Optional[str]:
        """获取快递单号对应的用户"""
        tracking_number_upper = tracking_number.strip().upper()
        for username, express_dict in self.user_express_data.items():
            if tracking_number_upper in express_dict:
                return username
        return None