from parser import DSLParser, ExpressDataParser
from intent_classifier import IntentClassifier
from interpreter import ResponseInterpreter, ConversationMode

def test_normal_user_shiwen():
    # 初始化系统组件
    dsl_parser = DSLParser("express.txt")
    express_parser = ExpressDataParser("stuff.txt")
    spark_config = {
        'url': 'wss://spark-api.xf-yun.com/v3.5/chat',
        'app_id': 'b2102e70',
        'api_secret': 'ZWFlNDFhZDY3NGUyYjFlZWE2NzAwOWZl',
        'api_key': 'e1fd327a593220e86b8d0135d2874b3c',
        'domain': 'generalv3.5'
    }
    intent_classifier = IntentClassifier(dsl_parser, spark_config)
    interpreter = ResponseInterpreter(dsl_parser, express_parser)

    # 用户输入列表
    user_inputs = [
        "shiwen",          # 1. 登录
        "我有哪些快递",    # 2. 查快递列表
        "快递到哪了",      # 3. 查物流
        "是的",            # 4. 确认切换模式
        "JT10088",         # 5. 输入单号查物流
        "取件码是多少",    # 6. 查取件码
        "是的"             # 7. 确认切换模式
    ]

    # 打开test1.txt（覆盖写入，编码UTF-8避免中文乱码）
    with open("test1.txt", "w", encoding="utf-8") as f:
        # 写入文件头部
        f.write("="*50 + "\n")
        f.write("普通用户shiwen功能测试记录\n")
        f.write("="*50 + "\n\n")

        # 模拟交互并写入文件
        for idx, user_input in enumerate(user_inputs, 1):
            # 处理意图和响应
            express_data = {
                'user_express_data': express_parser.get_user_express_data(),
                'available_users': express_parser.get_available_users()
            }
            intent = intent_classifier.classify_intent(
                user_input=user_input,
                is_admin=interpreter.admin_mode,
                current_user=interpreter.current_user,
                express_data=express_data
            )
            system_response = interpreter.process_user_message(user_input, intent)

            # 写入当前步骤到文件
            f.write(f"【步骤{idx}】用户输入：{user_input}\n")
            f.write(f"【步骤{idx}】系统响应：{system_response}\n")
            f.write("-"*30 + "\n\n")

    # 控制台提示文件生成
    print(f"✅ 普通用户测试完成！交互记录已写入：test1.txt")

if __name__ == "__main__":
    test_normal_user_shiwen()