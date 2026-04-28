import os
import re
import time
import pandas as pd
from openai import OpenAI
import concurrent.futures
from tqdm import tqdm

# ================= 配置区 =================
DEEPSEEK_API_KEY = "sk-114514"  # 请填入你的 Key
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1" # 如果你是中转站，请保持你原来的中转URL
MODEL_NAME = "deepseek-v4-pro"       # 保持你现在的模型名

INPUT_TXT = "input.txt"          
OUTPUT_CSV = "rewrite_result.csv" 
MAX_CONCURRENCY = 10              # 并行数量

SYSTEM_PROMPT = """                 #提示词，找到合适的放进去就行。
【角色设定】
你是一名文本润色助手，专门将疑似AI生成的语句改写成更自然、贴近真人的表达，风格上要符合本科论文的语境。
【任务目标】
对给定的待润色文本进行调整，使其口语化但保持正式感，通顺好读，降低“AIGC痕迹”，同时不改变原意与核心专业词汇。
【改写总则】
保留每句的专业术语不改变，若专业词过于密集无法替换则缩短该句；若句子中专业词较少或未出现，则在复述的同时适当拉长句子，添加解释或细节。
可以在不改变原意的前提下，用同义句整体替换。
【具体操作要求】
虚词增补
多添加“的、了、到、过、会、有、能、把”等口语化虚词，让句子带有自然说话的节奏。
序列词替换
删除“首先、其次、最后”等词语，根据语境改用“一是、二是、三是”“一方面、另一方面”“第一点（个方面）、第二点（个方面）、第三点（个方面）”等形式。
句式改造
减少句号的使用，多用逗号或分号连接句子，形成长短句交替的效果。通过变换句子前后结构，打破原文固定的语序。
词汇替换
经常出现的词语要换用同义词，将过于标准、正式的表达换成简单易懂的词语，使语气更平实。
长度控制
对于专业词密集的句子，直接缩短处理；对于专业词少或没有的句子，充分拉长，加入更多口语化成分。
人称规避
改写后的段落中不能出现“你、我、他”等人称代词。
字数保持
最终输出的总字数要与用户提供的原文大致保持一致。
"""
# ==========================================

client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)

def read_and_merge_paragraphs(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    raw_blocks = re.split(r'\n\s*\n', content)
    paragraphs = []
    for block in raw_blocks:
        merged_text = block.replace('\n', '').replace('\r', '').strip()
        if len(merged_text) >= 5:
            paragraphs.append(merged_text)
    return paragraphs

def rewrite_paragraph(text, max_retries=3):
    """带自动重试与截断校验的 API 调用"""
    
    for attempt in range(1, max_retries + 1):
        time.sleep(1.5)  # 基础缓冲
        
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"请重写以下段落：\n\n{text}"}
                ],
                temperature=0.8,
                max_tokens=4096, # 【核心修复1】将允许的最大输出长度提高到 4096
                timeout=120      # 【核心修复2】防止代理服务器长久卡死，设为120秒超时
            )
            
            choice = response.choices[0]
            result = choice.message.content.strip()
            finish_reason = choice.finish_reason
            
            # 【核心修复3】拦截空结果
            if not result:
                print(f"\n[警告] 第 {attempt} 次返回空值，正在准备重试...")
                time.sleep(3) # 遇到空值多等一会儿再试
                continue
                
            # 【核心修复4】拦截截断结果
            # 如果大模型是因为达到了 max_tokens 而停止，它的 finish_reason 会是 'length' 而不是 'stop'
            if finish_reason == "length":
                print(f"\n[警告] 文本输出被截断 (长度达标)，正在重新请求...")
                time.sleep(3)
                continue
                
            # 如果一切正常，成功拿到结果，直接返回！
            return result
            
        except Exception as e:
            print(f"\n[报错] 第 {attempt} 次请求发生异常: {e}")
            time.sleep(3)
            continue
            
    # 如果重试了 3 次依然不行，返回明确的错误标记，而不是空着
    return f"[多次请求失败，请手工处理] {text}"

def main():
    if not os.path.exists(INPUT_TXT):
        print(f"未找到文件 {INPUT_TXT}")
        return

    paragraphs = read_and_merge_paragraphs(INPUT_TXT)
    print(f"提取了 {len(paragraphs)} 个段落，准备开始处理...")

    rewritten_paragraphs = []
    # 使用 ThreadPoolExecutor
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_CONCURRENCY) as executor:
        results = list(tqdm(executor.map(rewrite_paragraph, paragraphs), total=len(paragraphs)))
        rewritten_paragraphs.extend(results)

    df = pd.DataFrame({'原段落': paragraphs, '改写后段落': rewritten_paragraphs})
    df.to_csv(OUTPUT_CSV, index=False, encoding='utf-8-sig')
    print("全部处理完成，结果已保存！")

if __name__ == "__main__":
    main()