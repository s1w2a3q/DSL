from typing import Dict, List, Optional, Tuple
from enum import Enum
import sys
import re
from parser import DSLParser, ExpressDataParser, Step
from intent_classifier import IntentClassifier

class ConversationMode(Enum):
    """对话模式枚举"""
    DEFAULT = "default"
    QUERY_EXPRESS_LOGISTICS = "查快递物流"
    QUERY_EXPRESS_LIST = "查询快递单号"
    PICKUP_CODE = "查取件码"
    HUMAN_SERVICE = "转人工"

class ResponseInterpreter:
    """响应解释器 - 适配DSL变量名，解决替换问题"""
    
    def __init__(self, dsl_parser: DSLParser, express_data_parser: ExpressDataParser):
        self.dsl_parser = dsl_parser
        self.express_data_parser = express_data_parser
        
        # 对话状态
        self.current_mode = ConversationMode.DEFAULT
        self.pending_switch = False
        self.target_intent = None
        self.conversation_history = []
        self.last_tracking_number = None
        self.current_user = None
        self.admin_mode = False
        self.should_exit = False
        
        # 管理员相关状态
        self.pending_admin_action = None
        self.pending_admin_data = None
        
        # 密码验证状态
        self.pending_password_verification = False
        self.password_attempts = 0
        self.max_password_attempts = 5
        
        # 验证人工客服相关DSL规则
        self._verify_human_service_rules()
    
    def _verify_human_service_rules(self):
        """验证人工客服相关DSL Step是否存在"""
        welcome_step = self.dsl_parser.get_step("human_service_welcome")
        continue_step = self.dsl_parser.get_step("human_service_continue")
        if not welcome_step:
            print(f"⚠️ 警告：DSL文件中未找到Step 'human_service_welcome'，请检查express.txt")
        if not continue_step:
            print(f"⚠️ 警告：DSL文件中未找到Step 'human_service_continue'，请检查express.txt")
    
    def get_response_text(self, step_id: str, context: Dict = None) -> str:
        """从DSL Step获取响应文本（添加调试）"""
        # 调试：打印调用信息
        print(f"\n=== 响应生成调试 ===")
        print(f"调用Step: {step_id}")
        print(f"传递的上下文: {context or '{}'}")
        
        step = self.dsl_parser.get_step(step_id)
        if not step:
            print(f"[错误] Step {step_id} 不存在")
            return self.dsl_parser.get_default_response()
        if not step.speak:
            print(f"[错误] Step {step_id} 没有Speak内容")
            return self.dsl_parser.get_default_response()
        
        # 确保context中所有值都是字符串
        safe_context = {}
        if context:
            for k, v in context.items():
                safe_context[k] = str(v) if v is not None else ""
        
        # 调用parser解析表达式
        result = self.dsl_parser.evaluate_expression(step.speak, safe_context)
        print(f"=== 响应生成结果: {result} ===\n")
        return result
    
    def set_current_user(self, username: str) -> bool:
        """设置当前用户"""
        username_lower = username.lower()
        available_users = self.express_data_parser.get_available_users()
        
        for existing_user in available_users:
            if existing_user.lower() == username_lower:
                self.current_user = existing_user
                admin_passwords = self.express_data_parser.get_admin_passwords()
                self.admin_mode = username in admin_passwords
                print(f"\n[用户设置] 用户已设置为: {existing_user}, 管理员: {self.admin_mode}")
                return True
        
        print(f"[用户设置] 用户不存在: {username}")
        return False
    
    def process_user_message(self, user_input: str, intent: Optional[str] = None) -> str:
        """处理用户消息并生成响应（密码验证状态下忽略intent）"""
        # 调试：打印用户输入
        print(f"\n==================== 新用户消息 ====================")
        print(f"用户输入: {user_input}")
        print(f"识别意图: {intent or '无'}")
        print(f"当前用户: {self.current_user or '未登录'}")
        print(f"管理员模式: {self.admin_mode}")
        print(f"密码验证状态: {self.pending_password_verification}")
        print(f"===================================================")
        
        # 记录对话历史
        self.conversation_history.append(("user", user_input))
        
        # 1. 检查是否处于密码验证状态（直接处理，不调用意图识别）
        if self.pending_password_verification:
            return self._handle_password_verification(user_input)
        
        # 2. 检查用户是否已登录
        if not self.current_user:
            return self._handle_user_login(user_input, intent)
        
        # 3. 用户已登录，正常处理消息
        else:
            if self.admin_mode:
                return self._process_admin_message(user_input, intent)
            else:
                return self._process_normal_user_message(user_input, intent)
    
    def _handle_password_verification(self, user_input: str) -> str:
        """处理密码验证（适配变量名：username管理员）"""
        admin_passwords = self.express_data_parser.get_admin_passwords()
        correct_password = admin_passwords.get(self.current_user)
        print(f"[密码验证] 输入密码: {user_input}, 正确密码: {correct_password}")
        
        if correct_password and user_input == correct_password:
            self.pending_password_verification = False
            self.password_attempts = 0
            self.should_exit = False
            # 关键修复：传递解析器识别的变量名“username管理员”
            return self.get_response_text("admin_login_success", {
                "username管理员": self.current_user  # 原变量名："username"
            })
        else:
            self.password_attempts += 1
            remaining_attempts = self.max_password_attempts - self.password_attempts
            
            if self.password_attempts >= self.max_password_attempts:
                max_attempts_msg = self.get_response_text("admin_login_max_attempts")
                self.should_exit = True
                print(max_attempts_msg)
                return max_attempts_msg
            else:
                # 传递字符串类型的remaining_attempts
                return self.get_response_text("admin_login_incorrect", {"remaining_attempts": str(remaining_attempts)})
    
    def _handle_user_login(self, user_input: str, intent: str) -> str:
        """处理用户登录"""
        available_users = self.express_data_parser.get_available_users()
        
        # 检查是否是有效的用户登录
        username_lower = user_input.lower()
        for existing_user in available_users:
            if existing_user.lower() == username_lower:
                if self.set_current_user(existing_user):
                    if self.admin_mode:
                        self.pending_password_verification = True
                        self.password_attempts = 0
                        return self.get_response_text("admin_login_prompt")
                    else:
                        return self.get_response_text("response_welcome", {"username": self.current_user})
                else:
                    return self.get_response_text("user_not_found")
        
        user_list = ", ".join(sorted(available_users))
        return self.get_response_text("login_required", {"user_list": user_list})
    
    def _process_admin_message(self, user_input: str, intent: str) -> str:
        """处理管理员消息"""
        if self.pending_admin_action:
            return self._handle_pending_admin_action(user_input)
        
        print(f"管理员识别到意图: {intent}")
        
        if intent == "查看快递列表":
            return self._get_all_express_info_response()
        elif intent == "添加物流信息":
            self.pending_admin_action = "ADD"
            return self.get_response_text("admin_add_prompt")
        elif intent == "删除物流信息":
            self.pending_admin_action = "DELETE"
            return self.get_response_text("admin_delete_prompt")
        elif intent == "修改物流信息":
            self.pending_admin_action = "UPDATE"
            return self.get_response_text("admin_update_prompt")
        else:
            return self.get_response_text("unknown_intent")
    
    def _handle_pending_admin_action(self, user_input: str) -> str:
        """处理待处理的管理员动作"""
        if self.pending_admin_action == "ADD":
            response = self._handle_add_express(user_input)
            self.pending_admin_action = None
            return response
        elif self.pending_admin_action == "DELETE":
            response = self._handle_delete_express(user_input)
            self.pending_admin_action = None
            return response
        elif self.pending_admin_action == "UPDATE":
            return self._handle_update_express(user_input)
        else:
            self.pending_admin_action = None
            return self.get_response_text("unknown_action")
    
    def _handle_add_express(self, user_input: str) -> str:
        """处理添加物流信息"""
        try:
            parts = [part.strip() for part in user_input.split(',')]
            if len(parts) < 4:
                return self.get_response_text("admin_add_format_error")
            
            username = parts[0]
            tracking_number = parts[1].upper()
            location = parts[2]
            
            try:
                days = int(parts[3])
            except ValueError:
                return self.get_response_text("admin_add_days_error")
            
            pickup_code = parts[4] if len(parts) > 4 and parts[4].strip() else None
            
            user_express_data = self.express_data_parser.get_user_express_data()
            if username not in user_express_data:
                user_express_data[username] = {}
            
            user_express_data[username][tracking_number] = (location, days, pickup_code)
            self.express_data_parser.save_to_file()
            
            return self.get_response_text("admin_add_success", {
                "username": username, 
                "tracking_number": tracking_number
            })
        
        except Exception as e:
            return self.get_response_text("admin_add_error", {"error": str(e)})
    
    def _handle_delete_express(self, user_input: str) -> str:
        """处理删除物流信息"""
        tracking_number = user_input.upper()
        user_express_data = self.express_data_parser.get_user_express_data()
        
        for username, express_dict in user_express_data.items():
            if tracking_number in express_dict:
                del express_dict[tracking_number]
                if not express_dict:
                    del user_express_data[username]
                
                self.express_data_parser.save_to_file()
                return self.get_response_text("admin_delete_success")
        
        return self.get_response_text("admin_delete_not_found")
    
    def _handle_update_express(self, user_input: str) -> str:
        """处理修改物流信息"""
        if not self.pending_admin_data:
            self.pending_admin_data = user_input
            return self.get_response_text("admin_update_data_prompt")
        
        tracking_number = self.pending_admin_data
        new_data = user_input
        user_express_data = self.express_data_parser.get_user_express_data()
        
        try:
            parts = [part.strip() for part in new_data.split(',')]
            if len(parts) < 4:
                response = self.get_response_text("admin_update_format_error")
                self.pending_admin_action = None
                self.pending_admin_data = None
                return response
            
            new_username = parts[0]
            new_tracking_number = parts[1].upper()
            location = parts[2]
            
            try:
                days = int(parts[3])
            except ValueError:
                response = self.get_response_text("admin_update_days_error")
                self.pending_admin_action = None
                self.pending_admin_data = None
                return response
            
            pickup_code = parts[4] if len(parts) > 4 else None
            
            # 查找旧记录
            found = False
            for username, express_dict in user_express_data.items():
                if tracking_number in express_dict:
                    found = True
                    break
            
            if not found:
                response = self.get_response_text("admin_update_not_found")
                self.pending_admin_action = None
                self.pending_admin_data = None
                return response
            
            # 删除旧记录
            for username, express_dict in user_express_data.items():
                if tracking_number in express_dict:
                    del express_dict[tracking_number]
                    if not express_dict:
                        del user_express_data[username]
                    break
            
            # 添加新记录
            if new_username not in user_express_data:
                user_express_data[new_username] = {}
            
            user_express_data[new_username][new_tracking_number] = (location, days, pickup_code)
            self.express_data_parser.save_to_file()
            
            return self.get_response_text("admin_update_success")
        
        except Exception as e:
            response = self.get_response_text("admin_update_error", {"error": str(e)})
            self.pending_admin_action = None
            self.pending_admin_data = None
            return response
    
    def _process_normal_user_message(self, user_input: str, intent: str) -> str:
        """处理普通用户消息"""
        user_express_data = self.express_data_parser.get_user_express_data()
        express_data = {
            'user_express_data': user_express_data,
            'available_users': self.express_data_parser.get_available_users()
        }
        
        # 转人工模式
        if self.current_mode == ConversationMode.HUMAN_SERVICE:
            return f"__HUMAN_SERVICE_INPUT__:{user_input}"
        
        # 查物流/取件码模式的单号校验
        if self.current_mode in [ConversationMode.QUERY_EXPRESS_LOGISTICS, ConversationMode.PICKUP_CODE]:
            user_input_stripped = user_input.strip()
            if re.match(r'^[A-Za-z0-9]+$', user_input_stripped):
                tracking_number = user_input_stripped.upper()
                owner = self.express_data_parser.get_tracking_number_owner(tracking_number)
                
                if owner is None:
                    return self.get_response_text("express_not_found")
                elif owner != self.current_user:
                    return self.get_response_text("express_other_user_privacy")
                else:
                    self.last_tracking_number = tracking_number
                    if self.current_mode == ConversationMode.QUERY_EXPRESS_LOGISTICS:
                        return self._format_express_info_response(tracking_number)
                    elif self.current_mode == ConversationMode.PICKUP_CODE:
                        return self._format_pickup_code_response(tracking_number)
        
        # 检查是否是快递单号
        if intent == "tracking_number":
            self.last_tracking_number = user_input.strip().upper()
            print(f"用户{self.current_user}识别到快递单号: {self.last_tracking_number}")
            
            if self.current_mode == ConversationMode.QUERY_EXPRESS_LOGISTICS:
                return self._format_express_info_response(self.last_tracking_number)
            elif self.current_mode == ConversationMode.PICKUP_CODE:
                return self._format_pickup_code_response(self.last_tracking_number)
            else:
                self.pending_switch = True
                self.target_intent = "查快递物流"
                return self.get_response_text("switch_confirm", {"target_intent": self.target_intent})
        
        # 模式切换确认
        elif self.pending_switch:
            print(f"处于模式切换确认状态，当前模式: {self.current_mode.value}, 目标模式: {self.target_intent}")
            
            temp_classifier = IntentClassifier(self.dsl_parser)
            answer_type = temp_classifier.classify_affirmative_negative(user_input)
            
            if answer_type != "unknown":
                if answer_type == "affirmative":
                    print(f"用户确认切换模式到: {self.target_intent}")
                    intent_to_mode = {
                        "查快递物流": ConversationMode.QUERY_EXPRESS_LOGISTICS,
                        "查询快递单号": ConversationMode.QUERY_EXPRESS_LIST,
                        "查取件码": ConversationMode.PICKUP_CODE,
                        "转人工": ConversationMode.HUMAN_SERVICE
                    }
                    self.current_mode = intent_to_mode.get(self.target_intent, ConversationMode.DEFAULT)
                    
                    if self.current_mode == ConversationMode.QUERY_EXPRESS_LIST:
                        response = self._format_express_list_response()
                    elif self.current_mode == ConversationMode.QUERY_EXPRESS_LOGISTICS and self.last_tracking_number:
                        response = self._format_express_info_response(self.last_tracking_number)
                    elif self.current_mode == ConversationMode.PICKUP_CODE and self.last_tracking_number:
                        response = self._format_pickup_code_response(self.last_tracking_number)
                    else:
                        if self.current_mode == ConversationMode.HUMAN_SERVICE:
                            response = self.get_response_text("human_service_welcome")
                        else:
                            response = self._get_intent_response(self.target_intent)
                    
                    self.pending_switch = False
                    self.target_intent = None
                    return response
                else:
                    print(f"用户拒绝切换模式，保持当前模式: {self.current_mode.value}")
                    mode_prompt_map = {
                        ConversationMode.QUERY_EXPRESS_LOGISTICS: "mode_query_express_logistics_prompt",
                        ConversationMode.QUERY_EXPRESS_LIST: "mode_query_express_list_prompt",
                        ConversationMode.PICKUP_CODE: "mode_pickup_code_prompt",
                        ConversationMode.HUMAN_SERVICE: "mode_transfer_human_prompt"
                    }
                    prompt_step_id = mode_prompt_map.get(self.current_mode)
                    if prompt_step_id:
                        prompt = self.get_response_text(prompt_step_id)
                        response = self.get_response_text("switch_continue", {"prompt": prompt})
                    else:
                        response = self.get_response_text("switch_continue_default")
                    self.pending_switch = False
                    self.target_intent = None
                    return response
            else:
                print(f"重新识别到意图: {intent}")
                if intent in ["查快递物流", "查询快递单号", "查取件码", "转人工"] and intent != self.current_mode.value:
                    self.target_intent = intent
                    return self.get_response_text("switch_confirm", {"target_intent": intent})
                else:
                    return self.get_response_text("switch_confirm", {"target_intent": self.target_intent})
        
        else:
            print(f"识别到意图: {intent}, 当前模式: {self.current_mode.value}")
            
            if intent in ["查快递物流", "查询快递单号", "查取件码", "转人工"]:
                if self.current_mode == ConversationMode.DEFAULT:
                    intent_to_mode = {
                        "查快递物流": ConversationMode.QUERY_EXPRESS_LOGISTICS,
                        "查询快递单号": ConversationMode.QUERY_EXPRESS_LIST,
                        "查取件码": ConversationMode.PICKUP_CODE,
                        "转人工": ConversationMode.HUMAN_SERVICE
                    }
                    self.current_mode = intent_to_mode.get(intent, ConversationMode.DEFAULT)
                    
                    if intent == "查询快递单号":
                        return self._format_express_list_response()
                    elif intent == "转人工":
                        response = self.get_response_text("human_service_welcome")
                        return response
                    else:
                        return self._get_intent_response(intent)
                elif intent != self.current_mode.value:
                    self.pending_switch = True
                    self.target_intent = intent
                    return self.get_response_text("switch_confirm", {"target_intent": intent})
                else:
                    if intent == "查询快递单号":
                        return self._format_express_list_response()
                    elif intent == "转人工":
                        response = self.get_response_text("human_service_continue")
                        return response
                    else:
                        return self._get_intent_response(intent)
            else:
                return self.get_response_text("unknown_intent")
    
    def _get_intent_response(self, intent: str) -> str:
        """根据意图获取响应"""
        intent_step_map = {
            "查快递物流": "query_express_logistics",
            "查询快递单号": "query_express_list",
            "查取件码": "pickup_code",
            "转人工": "transfer_human",
            "未知": "unknown_intent"
        }
        step_id = intent_step_map.get(intent, "unknown_intent")
        return self.get_response_text(step_id)
    
    def _format_express_info_response(self, tracking_number: str) -> str:
        """格式化快递信息响应（适配变量名：days天后到达）"""
        user_express_data = self.express_data_parser.get_user_express_data()
        if self.current_user in user_express_data:
            express_dict = user_express_data[self.current_user]
            if tracking_number in express_dict:
                location, days, _ = express_dict[tracking_number]
                print(f"[物流查询] 单号{tracking_number}: 地点{location}, 天数{days}")
                if days == 0:
                    return self.get_response_text("express_arrived", {"location": location})
                else:
                    # 关键修复：传递解析器识别的变量名“days天后到达”
                    return self.get_response_text("express_in_transit", {
                        "location": location,
                        "days天后到达": str(days)  # 原变量名："days"
                    })
        
        return self.get_response_text("express_not_found")
    
    def _format_pickup_code_response(self, tracking_number: str) -> str:
        """格式化取件码响应"""
        user_express_data = self.express_data_parser.get_user_express_data()
        if self.current_user in user_express_data:
            express_dict = user_express_data[self.current_user]
            if tracking_number in express_dict:
                location, days, pickup_code = express_dict[tracking_number]
                print(f"[取件码查询] 单号{tracking_number}: 取件码{pickup_code}")
                if days == 0 and pickup_code:
                    return self.get_response_text("pickup_code_available", {
                        "code": pickup_code, 
                        "location取件点取件": location  # 适配变量名：location取件点取件
                    })
                else:
                    return self.get_response_text("pickup_code_not_available")
        
        return self.get_response_text("express_not_found")
    
    def _format_express_list_response(self, ) -> str:
        """格式化快递列表响应"""
        user_express_data = self.express_data_parser.get_user_express_data()
        if self.current_user in user_express_data:
            express_numbers = list(user_express_data[self.current_user].keys())
            if not express_numbers:
                return self.get_response_text("express_list_empty")
            
            tracking_numbers = ",".join([f"<{tn}>" for tn in express_numbers])
            return self.get_response_text("express_list_format", {
                "username": self.current_user, 
                "tracking_numbers": tracking_numbers
            })
        else:
            return self.get_response_text("express_list_empty")
    
    def _get_all_express_info_response(self) -> str:
        """获取所有快递信息响应（适配变量名：days天）"""
        user_express_data = self.express_data_parser.get_user_express_data()
        admin_passwords = self.express_data_parser.get_admin_passwords()
        
        if not user_express_data:
            return self.get_response_text("admin_express_list_empty")
        
        result = self.get_response_text("admin_express_list_header")
        
        for username, express_dict in user_express_data.items():
            if username in admin_passwords:
                continue
                
            result += self.get_response_text("admin_express_list_user_header", {"username": username})
            
            for tracking_number, (location, days, pickup_code) in express_dict.items():
                if days == 0:
                    status = self.get_response_text("express_arrived_short")
                    pickup_info = f", {self.get_response_text('pickup_code_label')}: {pickup_code}" if pickup_code else ""
                else:
                    # 关键修复：传递解析器识别的变量名“days天”
                    status = self.get_response_text("express_in_transit_short", {
                        "days天": str(days)  # 原变量名："days"
                    })
                    pickup_info = ""
                
                result += self.get_response_text("admin_express_list_item", {
                    "tracking_number": tracking_number,
                    "location": location,
                    "status": status,
                    "pickup_info": pickup_info
                }) + "\n"
        
        return result
    
    def get_conversation_summary(self) -> str:
        """获取当前对话摘要"""
        admin_status = "管理员" if self.admin_mode else "普通用户"
        return self.get_response_text("conversation_summary", {
            "user": self.current_user, 
            "status": admin_status, 
            "mode": self.current_mode.value, 
            "pending": self.pending_switch, 
            "target": self.target_intent, 
            "tracking": self.last_tracking_number
        })
    
    def reset_conversation(self):
        """重置对话状态"""
        self.current_mode = ConversationMode.DEFAULT
        self.pending_switch = False
        self.target_intent = None
        self.last_tracking_number = None
        self.conversation_history = []
        self.pending_admin_action = None
        self.pending_admin_data = None
        self.pending_password_verification = False
        self.password_attempts = 0
    
    def logout(self):
        """退出登录"""
        self.current_user = None
        self.admin_mode = False
        self.reset_conversation()