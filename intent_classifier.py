from sparkai.llm.llm import ChatSparkLLM, ChunkPrintHandler
from sparkai.core.messages import ChatMessage
from parser import DSLParser

class IntentClassifier:
    """意图分类器 - 负责调用大模型分析用户意图"""
    
    def __init__(self, dsl_parser: DSLParser, spark_config: dict=None):
        self.dsl_parser = dsl_parser
        self.spark_config = spark_config
        self.spark = None
    
    def _initialize_spark_llm(self) -> ChatSparkLLM:
        """初始化星火大模型"""
        if not self.spark_config:
            raise ValueError("星火大模型配置不能为空，请传入有效的 spark_config")
        return ChatSparkLLM(
            spark_api_url=self.spark_config['url'],
            spark_app_id=self.spark_config['app_id'],
            spark_api_key=self.spark_config['api_key'],
            spark_api_secret=self.spark_config['api_secret'],
            spark_llm_domain=self.spark_config['domain'],
            streaming=False,
        )
    
    def classify_intent(self, user_input: str, is_admin: bool = False, 
                       current_user: str = None, express_data: dict = None) -> str:
        """分类用户意图"""
        # 检查是否是快递单号
        if current_user and not is_admin and self._is_user_tracking_number(current_user, user_input, express_data):
            return "tracking_number"
        
        # 检查是否是用户登录
        if express_data and self._is_valid_user(user_input, express_data.get('available_users', set())):
            return "user_login"
        
        # 调用大模型识别意图
        if not self.spark:
            self.spark = self._initialize_spark_llm()
        return self._classify_with_llm(user_input, is_admin)
    
    def _is_user_tracking_number(self, username: str, text: str, express_data: dict) -> bool:
        """检查文本是否是当前用户的快递单号"""
        if not username or not express_data:
            return False
        
        text = text.strip().upper()
        user_data = express_data.get('user_express_data', {}).get(username, {})
        return text in user_data
    
    def _is_valid_user(self, username: str, available_users: set) -> bool:
        """检查用户名是否有效"""
        if not available_users:
            return False
            
        username_lower = username.lower()
        for existing_user in available_users:
            if existing_user.lower() == username_lower:
                return True
        return False
    
    def _classify_with_llm(self, user_input: str, is_admin: bool) -> str:
        """使用大模型分类意图"""
        system_prompt = self.dsl_parser.get_system_prompt(is_admin)
        
        messages = [
            ChatMessage(role='system', content=system_prompt),
            ChatMessage(role='user', content=user_input)
        ]
        
        handler = ChunkPrintHandler()
        try:
            result = self.spark.generate([messages], callbacks=[handler])
            intent = self._extract_intent(str(result), is_admin)
            return intent
        except Exception as e:
            print(f"大模型调用出错: {e}")
            return "未知"
    
    def _extract_intent(self, raw_text: str, is_admin: bool) -> str:
        """从大模型返回文本中提取意图"""
        if is_admin:
            admin_intents = ["查看快递列表", "添加物流信息", "删除物流信息", "修改物流信息", "未知"]
            for intent in admin_intents:
                if intent in raw_text: 
                    return intent
        else:
            user_intents = ["查快递物流", "查询快递单号", "查取件码", "转人工", "未知"]
            for intent in user_intents:
                if intent in raw_text: 
                    return intent
        return "未知"
    
    def classify_affirmative_negative(self, user_input: str) -> str:
        """判断用户输入是肯定回答还是否定回答"""
        affirmative_words = self.dsl_parser.get_affirmative_words()
        negative_words = self.dsl_parser.get_negative_words()
        
        user_input_lower = user_input.lower().strip()
        
        # 检查是否包含否定词
        for word in negative_words:
            if word in user_input_lower:
                return "negative"
        
        # 检查是否包含肯定词
        for word in affirmative_words:
            if word in user_input_lower:
                return "affirmative"
        
        return "unknown"