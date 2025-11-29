from parser import DSLParser, ExpressDataParser
from intent_classifier import IntentClassifier
from interpreter import ResponseInterpreter, ConversationMode

def test_admin_eth():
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
        "eth",              # 1. 登录管理员账号
        "123",              # 2. 错误密码
        "789",              # 3. 正确密码
        "总共有哪些快递",    # 4. 查所有快递
        "我想删掉一条记录",  # 5. 触发删除
        "CC999"             # 6. 输入删除单号
    ]

    # 打开test2.txt（覆盖写入）
    with open("test2.txt", "w", encoding="utf-8") as f:
        # 文件头部
        f.write("="*50 + "\n")
        f.write("管理员eth功能测试记录\n")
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

            # 写入文件
            f.write(f"【步骤{idx}】用户输入：{user_input}\n")
            f.write(f"【步骤{idx}】系统响应：{system_response}\n")
            f.write("-"*30 + "\n\n")

        # 追加删除验证结果
        all_express = express_parser.get_user_express_data()
        deleted = not any("CC999" in ed for ed in all_express.values())
        f.write(f"【验证结果】单号CC999是否删除：{'是' if deleted else '否'}\n")

    # 控制台提示
    print(f"✅ 管理员测试完成！交互记录已写入：test2.txt")

if __name__ == "__main__":
    test_admin_eth()