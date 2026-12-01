#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把两份 TPR PDF 转成可入语料的 tpr.csv。

来源（百度网盘，2026-12-01 用户分享）：
  1)《SSS儿歌 TPR指令.pdf》100 条，带「歌曲来源+重点词」，分生活指令/游戏互动/全身反应
  2)《亲子英语五感指令.pdf》实为《300句亲子英语TPR指令》，分面部表情/身体动作/日常动作

原始文本是 PDF 抽出来的，有几类伤必须在这里修，不然会进语料：
  · 词粘连（yourthings / touch yourtoes / pointyour finger）
  · 全角部首（⾛ ⼤ ⼿ ⼀ ⽿ ⽯ ⼑ ⾷）→ 正常汉字
  · 错字（paer→paper、做下→坐下、节手→拍手、belly botton→button、bal→ball）
  · 乱码（���）→ 直接丢该行

处理规则（用户 2026-12-01 明确要求）：
  1. 重复指令只留一条 —— 去重键是去掉标点空格后的全小写英文。
     同一句在两份 PDF 里都出现时，保留信息更全的那条（一般是有歌曲来源的）。
  2. 按场景分（也可按儿歌分）：每条落到一个现有场景，落不下的进 4 个新场景
     （TPR 动作游戏 / 玩球 / 表情游戏 / 模仿动物）。歌曲来源另存一列，不丢。
  3. 单个动作动词拓展成短语或简单句（jump→Jump up and down!、run→Run to me!），
     不能把光秃秃一个词丢给妈妈，她不知道怎么开口。

输出 tpr.csv 的字段和主语料一致（除 song），由 build_corpus.py 并进去。
"""
import csv
import pathlib
import re

OUT = pathlib.Path(__file__).parent / "tpr.csv"

# 新场景：现有 183 个场景里找不到落点的，归到这四个
S_MOVE = "TPR 动作游戏"
S_BALL = "玩球"
S_FACE = "表情游戏"
S_ANIMAL = "模仿动物"

# (场景, 英文, 中文, 歌曲来源)
# 歌曲来源只填 PDF 里明确写了的，没写的留空——不猜。
ROWS = [
    # ── 面部表情 · 表情游戏 ──────────────────────────────
    (S_FACE, "Make a happy face.", "做个开心的表情。", "If You're Happy"),
    (S_FACE, "Make a sad face.", "做个难过的表情。", ""),
    (S_FACE, "Make a surprised face.", "做个惊讶的表情。", ""),
    (S_FACE, "Make an angry face.", "做个生气的表情。", ""),
    (S_FACE, "Make a funny face.", "做个鬼脸。", ""),
    (S_FACE, "Make a scared face.", "做个害怕的表情。", ""),
    (S_FACE, "Make a silly face.", "做个傻乎乎的表情。", ""),
    (S_FACE, "Laugh out loud.", "大声笑一个。", ""),
    (S_FACE, "Giggle and laugh.", "咯咯笑起来。", ""),
    (S_FACE, "Show your smile.", "笑给我看看。", ""),
    (S_FACE, "Pretend to cry.", "假装哭一下。", ""),
    (S_FACE, "Pretend to sneeze.", "假装打个喷嚏。", ""),
    (S_FACE, "Pretend to cough.", "假装咳两下。", ""),
    (S_FACE, "Wrinkle up your eyebrows.", "皱皱眉头。", ""),
    (S_FACE, "Wink at me.", "冲我眨眨眼。", ""),
    (S_FACE, "Scrunch up your face.", "把脸皱成一团。", ""),
    (S_FACE, "Chin up.", "抬起下巴。", ""),
    ("表达爱意", "Blow a kiss.", "给我一个飞吻。", ""),
    ("表达爱意", "Kiss mommy.", "亲亲妈妈。", ""),
    (S_FACE, "Show me a big smile.", "笑一个给我看。", ""),

    # ── 面部 · 认识身体部位 ──────────────────────────────
    ("认识身体部位", "Feel your forehead.", "摸摸你的额头。", ""),
    ("认识身体部位", "Touch your eyebrow.", "摸摸眉毛。", ""),
    ("认识身体部位", "Touch your eyelashes.", "摸摸睫毛。", ""),
    ("认识身体部位", "Blink your eyes.", "眨眨眼睛。", ""),
    ("认识身体部位", "Open your eyes.", "睁开眼睛。", ""),
    ("认识身体部位", "Close your eyes.", "闭上眼睛。", ""),
    ("认识身体部位", "Cover your eyes.", "把眼睛捂起来。", ""),
    ("认识身体部位", "Pull your ears.", "拽拽耳朵。", ""),
    ("认识身体部位", "Grab your ears.", "抓住你的耳朵。", ""),
    ("认识身体部位", "Rub your earlobe.", "摸摸耳垂。", ""),
    ("认识身体部位", "Wiggle your ears.", "动动耳朵。", "Wag Your Tail"),
    ("认识身体部位", "Wiggle your nose.", "耸耸鼻子。", ""),
    ("认识身体部位", "Sniff your nose.", "嗅一嗅。", ""),
    ("认识身体部位", "Blow your nose.", "擤擤鼻涕。", ""),
    ("认识身体部位", "Tap your nose.", "轻点一下鼻子。", ""),
    ("认识身体部位", "Pinch your nose.", "捏住鼻子。", ""),
    ("认识身体部位", "Touch your nose.", "摸摸鼻子。", ""),
    ("认识身体部位", "Pick your nose.", "挖挖鼻孔。", ""),
    ("认识身体部位", "Wipe your mouth.", "擦擦嘴巴。", ""),
    ("认识身体部位", "Open your mouth.", "张开嘴巴。", ""),
    ("认识身体部位", "Close your mouth.", "闭上嘴巴。", ""),
    ("认识身体部位", "Stick out your tongue.", "把舌头伸出来。", ""),
    ("认识身体部位", "Put your tongue back in.", "舌头收回去。", ""),
    ("认识身体部位", "Touch your chin.", "摸摸下巴。", ""),
    ("认识身体部位", "Touch your cheeks.", "摸摸脸颊。", ""),
    ("认识身体部位", "Pinch your cheeks.", "捏捏脸颊。", ""),
    ("认识身体部位", "Touch your face.", "摸摸脸。", ""),
    ("认识身体部位", "Rub your face.", "揉揉脸。", ""),

    # ── 头颈肩 ──────────────────────────────────────────
    ("认识身体部位", "Nod your head.", "点点头。", ""),
    ("认识身体部位", "Shake your head.", "摇摇头。", ""),
    ("认识身体部位", "Tap your head.", "轻轻拍拍头。", ""),
    ("认识身体部位", "Touch your head.", "摸摸头。", ""),
    ("认识身体部位", "Turn your head.", "把头转过来。", ""),
    ("认识身体部位", "Turn your neck.", "扭扭脖子。", ""),
    ("认识身体部位", "Touch your neck.", "摸摸脖子。", ""),
    ("认识身体部位", "Raise your shoulders.", "耸耸肩。", ""),
    ("认识身体部位", "Shake your shoulders.", "抖抖肩膀。", ""),
    ("认识身体部位", "Scratch your back.", "挠挠背。", ""),
    ("认识身体部位", "Tickle your armpit.", "挠挠腋窝。", ""),

    # ── 手臂手 ──────────────────────────────────────────
    ("认识身体部位", "Straighten your arms.", "把手臂伸直。", ""),
    ("认识身体部位", "Cross your arms.", "把手臂交叉起来。", ""),
    ("认识身体部位", "Wave your arms.", "挥挥手臂。", ""),
    ("认识身体部位", "Pinch your arm.", "捏捏胳膊。", ""),
    ("认识身体部位", "Put your arms up.", "把手臂举起来。", ""),
    ("认识身体部位", "Put your arms down.", "把手臂放下来。", ""),
    ("认识身体部位", "Touch your elbow.", "摸摸胳膊肘。", ""),
    ("认识身体部位", "Bend your elbow.", "弯弯胳膊肘。", ""),
    ("认识身体部位", "Clap your hands.", "拍拍手。", "Hello Hello / Wag Your Tail"),
    ("认识身体部位", "Rub your hands.", "搓搓手。", ""),
    ("认识身体部位", "Put your hands up.", "把双手举起来。", ""),
    ("认识身体部位", "Raise your right hand.", "举起右手。", ""),
    ("认识身体部位", "Wave your hands.", "挥挥手。", ""),
    ("认识身体部位", "Hold my hand.", "握住我的手。", ""),
    ("认识身体部位", "Give me a high five.", "跟我击个掌。", ""),
    ("认识身体部位", "Bend your wrist.", "弯弯手腕。", ""),
    ("认识身体部位", "Shake your fingers.", "晃晃手指头。", ""),
    ("认识身体部位", "Wiggle your fingers.", "扭扭手指头。", ""),
    ("认识身体部位", "Count five fingers.", "数数五根手指。", ""),
    ("认识身体部位", "Snap your fingers.", "打个响指。", ""),
    ("认识身体部位", "Point your finger up.", "手指向上指。", "One Little Finger"),
    ("认识身体部位", "Point your finger down.", "手指向下指。", "One Little Finger"),
    ("认识身体部位", "Give me a thumbs up.", "竖个大拇指。", ""),
    ("认识身体部位", "Pinky promise.", "拉钩。", ""),
    ("认识身体部位", "Make a fist.", "握紧拳头。", ""),
    ("认识身体部位", "Thump your chest.", "捶捶胸口。", "Wag Your Tail"),
    ("认识身体部位", "Rub your tummy.", "揉揉肚子。", ""),
    ("认识身体部位", "Pat your tummy.", "拍拍肚子。", ""),
    ("认识身体部位", "Pinch your tummy.", "捏捏肚子。", ""),
    ("认识身体部位", "Touch your belly button.", "摸摸肚脐眼。", ""),
    ("认识身体部位", "Tickle your tummy.", "挠挠肚子。", ""),
    ("认识身体部位", "Wiggle your bottom.", "扭扭屁股。", ""),
    ("认识身体部位", "Wiggle your hips.", "扭扭胯。", ""),
    ("认识身体部位", "Pat your lap.", "拍拍大腿。", ""),
    ("认识身体部位", "Tickle your knees.", "挠挠膝盖。", ""),
    ("认识身体部位", "Bend your knees.", "弯弯膝盖。", "Wag Your Tail"),
    ("认识身体部位", "Bend your legs.", "弯弯腿。", ""),
    ("认识身体部位", "Cross your legs.", "把腿交叉起来。", ""),
    ("认识身体部位", "Kick your legs.", "踢踢腿。", ""),
    ("认识身体部位", "Put your legs up.", "把腿抬起来。", ""),
    ("认识身体部位", "Put your legs down.", "把腿放下来。", ""),
    ("认识身体部位", "Pinch your legs.", "捏捏腿。", ""),
    ("认识身体部位", "Touch your legs.", "摸摸腿。", ""),
    ("认识身体部位", "Touch your ankle.", "摸摸脚踝。", ""),
    ("认识身体部位", "Stomp your feet.", "跺跺脚。", "If You're Happy"),
    ("认识身体部位", "Shake your feet.", "晃晃脚。", ""),
    ("认识身体部位", "Tap your feet.", "点点脚。", ""),
    ("认识身体部位", "Wiggle your toes.", "动动脚趾头。", ""),
    ("认识身体部位", "Shake your toes.", "晃晃脚趾头。", ""),
    ("认识身体部位", "Touch the ground.", "摸摸地面。", ""),
    ("认识身体部位", "Show me your right hand.", "让我看看你的右手。", ""),
    ("认识身体部位", "Where is your thumb?", "大拇指在哪里呀？", "Where Is Thumbkin"),
    ("认识身体部位", "Two eyes.", "两只眼睛。", "My Teddy Bear"),
    ("认识身体部位", "One nose.", "一个鼻子。", "My Teddy Bear"),
    ("认识身体部位", "Two ears.", "两只耳朵。", ""),
    ("认识身体部位", "Two arms.", "两条胳膊。", ""),
    ("认识身体部位", "Two legs.", "两条腿。", ""),
    ("认识身体部位", "One foot.", "一只脚。", ""),
    ("认识身体部位", "Four paws.", "四只爪子。", "My Teddy Bear"),

    # ── 动作游戏（走跑跳转） ─────────────────────────────
    (S_MOVE, "Jump up and down.", "跳一跳。", "Walking Walking"),
    (S_MOVE, "Run to me.", "跑过来找妈妈。", "Walking Walking"),
    (S_MOVE, "Let's walk together.", "我们一起走。", "Walking Walking"),
    (S_MOVE, "Hop on one foot.", "单脚跳。", "Walking Walking"),
    (S_MOVE, "Stop right there.", "停在那儿别动。", "Walking Walking"),
    (S_MOVE, "Walk on your tiptoes.", "踮着脚尖走。", "Walking Walking"),
    (S_MOVE, "Let's swim.", "我们来游泳。", "Walking Walking"),
    (S_MOVE, "Let's go to sleep.", "我们睡觉吧。", "Walking Walking"),
    (S_MOVE, "Wake up!", "醒醒啦。", "Walking Walking"),
    (S_MOVE, "Turn around.", "转个圈。", "Hello Hello"),
    (S_MOVE, "Spin around.", "转一大圈。", ""),
    (S_MOVE, "Twirl your whole body.", "全身转一圈。", ""),
    (S_MOVE, "Twirl with both arms up.", "举着双手转圈。", ""),
    (S_MOVE, "Stretch up high.", "往上伸得高高的。", "Hello Hello"),
    (S_MOVE, "Stretch your body.", "伸展一下身体。", ""),
    (S_MOVE, "Stretch your arms.", "伸展手臂。", ""),
    (S_MOVE, "Squat down.", "蹲下来。", ""),
    (S_MOVE, "Bend over.", "弯下腰。", ""),
    (S_MOVE, "Bounce up and down.", "上下弹一弹。", ""),
    (S_MOVE, "Do jumping jacks.", "做开合跳。", ""),
    (S_MOVE, "March in a circle.", "绕着圈踏步走。", ""),
    (S_MOVE, "Skip along.", "蹦蹦跳跳地走。", ""),
    (S_MOVE, "Run in place.", "原地跑一跑。", ""),
    (S_MOVE, "Balance on one leg.", "单腿站好别晃。", ""),
    (S_MOVE, "Turn right.", "向右转。", ""),
    (S_MOVE, "Turn left.", "向左转。", ""),
    (S_MOVE, "Look up.", "向上看。", ""),
    (S_MOVE, "Look down.", "向下看。", ""),
    (S_MOVE, "Look to your left.", "往左边看。", ""),
    (S_MOVE, "Look to your right.", "往右边看。", ""),
    (S_MOVE, "Look backwards.", "往后看。", ""),
    (S_MOVE, "Look forward.", "往前看。", ""),
    (S_MOVE, "Two steps forward.", "往前走两步。", ""),
    (S_MOVE, "Two steps backwards.", "往后退两步。", ""),
    (S_MOVE, "Walk backwards.", "倒着走。", ""),
    (S_MOVE, "Walk sideways.", "横着走。", ""),
    (S_MOVE, "Walk around the circle.", "绕着圈走。", ""),
    (S_MOVE, "Side step to the left.", "向左边侧着走。", ""),
    (S_MOVE, "Shuffle to the right.", "往右边挪两步。", ""),
    (S_MOVE, "Move in closer.", "往里靠一点。", ""),
    (S_MOVE, "Stand back a little.", "往后退一点。", ""),
    (S_MOVE, "Let's make a circle.", "我们围个圈。", "Make a Circle"),
    (S_MOVE, "Sit down.", "坐下来。", "Make a Circle"),
    (S_MOVE, "Stand up.", "站起来。", ""),
    (S_MOVE, "Let's line up.", "我们排好队。", "Line Up"),
    (S_MOVE, "Make a line.", "排成一条线。", "Line Up"),
    (S_MOVE, "Hands by your side.", "手放在身体两边。", "Line Up"),
    (S_MOVE, "Move slowly.", "慢慢走。", "Line Up"),
    (S_MOVE, "Round and round.", "一圈一圈转。", "The Wheels on the Bus"),
    (S_MOVE, "Up and down.", "上上下下。", "The Wheels on the Bus"),
    (S_MOVE, "From side to side.", "左右摇一摇。", "Head Shoulders Knees and Toes"),
    (S_MOVE, "Rock, scissors, paper.", "石头剪刀布。", "Rock Scissors Paper"),
    (S_MOVE, "Put them in your lap.", "放在腿上。", "Open Shut Them"),
    (S_MOVE, "Let's open and shut.", "打开又合上。", "Open Shut Them"),
    (S_MOVE, "Sing it loud.", "大声唱。", "Open Shut Them"),
    (S_MOVE, "Sing it quietly.", "小声唱。", "Open Shut Them"),
    (S_MOVE, "Let's go fast.", "我们快一点。", "Open Shut Them"),
    (S_MOVE, "Let's go slow.", "我们慢一点。", "Open Shut Them"),
    (S_MOVE, "Roll over.", "翻个身。", ""),
    (S_MOVE, "Roll forward.", "往前滚一下。", ""),
    (S_MOVE, "Lie down.", "躺下来。", ""),
    (S_MOVE, "Lie on your tummy.", "趴着。", ""),
    (S_MOVE, "Sit up straight.", "坐直了。", ""),
    (S_MOVE, "Let's play.", "我们一起玩。", "Hide and Seek"),
    (S_MOVE, "Do a fist pump.", "握拳给自己加油。", ""),
    (S_MOVE, "Let's dance.", "我们跳舞吧。", ""),
    (S_MOVE, "Dance like a robot.", "像机器人一样跳舞。", ""),
    (S_MOVE, "Dance like a superhero.", "像超人一样跳舞。", ""),
    (S_MOVE, "Dance on your tippy toes.", "踮着脚尖跳舞。", ""),
    (S_MOVE, "Do the funky chicken.", "跳一段搞怪小鸡舞。", ""),
    (S_MOVE, "Dance with a partner.", "找个舞伴一起跳。", ""),
    (S_MOVE, "Sing a song.", "唱首歌。", ""),
    (S_MOVE, "Let's play hide and seek.", "我们玩捉迷藏。", "Hide and Seek"),

    # ── 模仿动物 ────────────────────────────────────────
    (S_ANIMAL, "Wag your tail.", "摇摇尾巴。", "Wag Your Tail"),
    (S_ANIMAL, "Fly like a plane.", "像飞机一样飞。", ""),
    (S_ANIMAL, "Fly like a butterfly.", "像蝴蝶一样飞。", ""),
    (S_ANIMAL, "Waddle like a duck.", "像小鸭子一样摇摇摆摆走。", ""),
    (S_ANIMAL, "Slither like a snake.", "像蛇一样扭着爬。", ""),
    (S_ANIMAL, "Do the crab walk.", "像螃蟹一样横着走。", ""),
    (S_ANIMAL, "Walk like an elephant.", "像大象一样重重地走。", ""),
    (S_ANIMAL, "Gallop like a horse.", "像马一样跑。", ""),
    (S_ANIMAL, "Hop like a kangaroo.", "像袋鼠一样蹦。", ""),
    (S_ANIMAL, "Pretend to swim.", "假装在游泳。", ""),

    # ── 玩球 ────────────────────────────────────────────
    (S_BALL, "Kick the ball.", "踢球。", ""),
    (S_BALL, "Bounce the ball.", "拍球。", ""),
    (S_BALL, "Roll the ball.", "把球滚过来。", ""),
    (S_BALL, "Catch the ball.", "接球。", ""),
    (S_BALL, "Throw the ball.", "把球扔过来。", ""),
    (S_BALL, "Pass the ball.", "把球传给我。", ""),
    (S_BALL, "Pick up the ball.", "把球捡起来。", ""),

    # ── 洗澡 / 洗手 / 洗脸 / 刷牙 / 梳头 ────────────────
    ("洗头", "Wash your hair.", "洗洗头发。", "The Bath Song"),
    ("洗香香", "Wash your feet.", "洗洗脚。", "The Bath Song"),
    ("洗香香", "Wash your knees.", "洗洗膝盖。", "The Bath Song"),
    ("洗香香", "Wash your shoulders.", "洗洗肩膀。", "The Bath Song"),
    ("洗香香", "Wash your tummy.", "洗洗肚子。", "The Bath Song"),
    ("洗香香", "Take a bath.", "我们洗澡啦。", ""),
    ("洗香香", "Dry off with the towel.", "用毛巾擦干。", ""),
    ("洗衣服", "Wash your socks.", "洗洗袜子。", ""),
    ("洗手", "Wash your hands.", "洗洗手。", ""),
    ("洗手", "Dry your hands.", "把手擦干。", ""),
    ("洗手", "Turn on the faucet.", "打开水龙头。", ""),
    ("洗手", "Turn off the faucet.", "关掉水龙头。", ""),
    ("洗脸（儿童版）", "Wash your face.", "洗洗脸。", "This Is the Way"),
    ("刷牙", "Brush your teeth.", "刷刷牙齿。", "This Is the Way"),
    ("刷牙", "Open wide for the brush.", "张大嘴，我来刷。", ""),
    ("梳头发", "Comb your hair.", "梳梳头发。", "This Is the Way"),
    ("梳头发", "Look into the mirror.", "照照镜子。", ""),

    # ── 穿衣服 ──────────────────────────────────────────
    ("穿衣服", "Put on your shoes.", "把鞋穿上。", "Put On Your Shoes"),
    ("穿衣服", "Put on your pants.", "把裤子穿上。", "Put On Your Shoes"),
    ("穿衣服", "Put on your coat.", "把外套穿上。", "Put On Your Shoes"),
    ("穿衣服", "Put on your hat.", "把帽子戴上。", "Put On Your Shoes"),
    ("穿衣服", "Take off your hat.", "把帽子摘下来。", ""),
    ("穿衣服", "Take off your coat.", "把外套脱下来。", ""),
    ("穿衣服", "Take off your pants.", "把裤子脱下来。", ""),
    ("穿衣服", "Put on your socks.", "把袜子穿上。", ""),
    ("穿衣服", "Take off your socks.", "把袜子脱下来。", ""),
    ("穿衣服", "Take off your shoes.", "把鞋脱下来。", ""),
    ("穿衣服", "Tie your shoes.", "系鞋带。", ""),
    ("穿衣服", "Button your shirt.", "把扣子扣好。", ""),
    ("穿衣服", "Roll up your sleeves.", "把袖子卷起来。", ""),
    ("穿衣服", "Fold the clothes.", "把衣服叠好。", ""),
    ("穿衣服", "Put on your bib.", "把围嘴戴上。", ""),

    # ── 吃喝 ────────────────────────────────────────────
    ("吃饭", "Are you hungry?", "你饿了吗？", "Are You Hungry?"),
    ("吃饭", "I'm full.", "我吃饱了。", "Are You Hungry?"),
    ("吃饭", "Yum yum!", "好吃好吃。", "Are You Hungry?"),
    ("吃饭", "Eat your lunch.", "吃午饭啦。", ""),
    ("吃饭", "Drink some water.", "喝点水。", ""),
    ("吃饭", "Open your snack bag.", "把零食袋打开。", ""),
    ("吃水果", "Eat your apple.", "吃苹果。", ""),
    ("喝牛奶", "Drink your milk.", "把牛奶喝了。", ""),

    # ── 上厕所 / 换尿布 ─────────────────────────────────
    ("上厕所", "Sit on the potty.", "坐在小马桶上。", "Sitting on the Potty"),
    ("上厕所", "It's potty time.", "该上厕所啦。", "Sitting on the Potty"),
    ("上厕所", "Flush the toilet.", "冲马桶。", ""),
    ("上厕所", "Let's go pee-pee.", "尿尿啦。", ""),
    ("上厕所", "Let's go poop.", "拉臭臭啦。", ""),

    # ── 收拾 / 家务 ─────────────────────────────────────
    ("收拾屋子", "Clean up.", "收拾干净。", "Clean Up"),
    ("收拾屋子", "Put your things away.", "把东西收起来。", "Clean Up"),
    ("收拾屋子", "Pick up your toys.", "把玩具捡起来。", "Clean Up"),
    ("收拾屋子", "Pick up your books.", "把书收起来。", ""),
    ("收拾屋子", "Pick up your shoes.", "把鞋捡起来。", "Clean Up"),
    ("收拾屋子", "Pick up the rubbish.", "把垃圾捡起来。", ""),
    ("收拾屋子", "Throw it away.", "把它扔掉。", ""),
    ("收拾屋子", "Put it back.", "放回原处。", ""),
    ("收拾屋子", "Clean up your room.", "收拾你的房间。", ""),
    ("收拾屋子", "Put it on the table.", "放到桌上。", ""),
    ("收拾屋子", "Put it under the chair.", "放到椅子下面。", ""),
    ("做家务", "Make the bed.", "铺床。", ""),
    ("做家务", "Change the sheets.", "换床单。", ""),
    ("做家务", "Sweep the floor.", "扫扫地。", ""),
    ("做家务", "Mop the floor.", "拖拖地。", ""),
    ("做家务", "Wipe the table.", "擦擦桌子。", ""),
    ("洗碗", "Wash the dishes.", "洗碗。", ""),

    # ── 睡觉 / 起床 ─────────────────────────────────────
    ("说晚安", "Lie down and close your eyes.", "躺好，闭上眼睛。", ""),
    ("说晚安", "Time for bed.", "该睡觉啦。", ""),
    ("睡午觉", "Take a nap.", "睡个小觉。", "If You're Happy"),
    ("起床", "Wake up, sleepyhead.", "起床啦，小懒虫。", ""),

    # ── 出门 / 家居 ─────────────────────────────────────
    ("出去玩", "Let's go outside.", "我们出去玩。", ""),
    ("坐电梯", "Call the elevator.", "按一下电梯。", ""),
    ("坐电梯", "Press the button.", "按按钮。", ""),
    ("看电视", "Turn on the TV.", "打开电视。", ""),
    ("看电视", "Turn off the TV.", "关掉电视。", ""),
    ("基本互动", "Turn on the light.", "开灯。", ""),
    ("基本互动", "Turn off the light.", "关灯。", ""),
    ("基本互动", "Open the door.", "开门。", ""),
    ("基本互动", "Close the door.", "关门。", ""),
    ("基本互动", "Knock on the door.", "敲敲门。", ""),
    ("基本互动", "Ring the doorbell.", "按门铃。", ""),
    ("基本互动", "Open the curtains.", "拉开窗帘。", ""),
    ("基本互动", "Close the curtains.", "拉上窗帘。", ""),
    ("基本互动", "Open the bottle.", "把瓶子打开。", ""),
    ("基本互动", "Come here.", "过来。", ""),
    ("基本互动", "Come back.", "回来。", ""),
    ("基本互动", "Look at me.", "看着我。", ""),
    ("基本互动", "Face me.", "面向我。", ""),
    ("基本互动", "Hold me.", "抱抱我。", ""),
    ("基本互动", "Look out the window.", "看看窗外。", ""),
    ("基本互动", "Show me.", "给我看看。", ""),
    ("基本互动", "Give it to me.", "给我。", ""),
    ("基本互动", "Here I am.", "我在这儿呢。", "Where Is Thumbkin"),
    ("基本互动", "Go forward.", "往前走吧。", ""),
    ("基本互动", "Put it down.", "放下。", ""),
    ("基本互动", "Drop it.", "松手。", ""),
    ("基本互动", "Pick it up.", "捡起来。", ""),
    ("基本互动", "Pretend to make a phone call.", "假装打个电话。", ""),
    ("基本互动", "Pretend to play the drums.", "假装打鼓。", ""),
    ("基本互动", "Pretend to play the horn.", "假装吹小号。", ""),
    ("基本互动", "Pretend to play the air guitar.", "假装弹吉他。", ""),
    ("基本互动", "Wave bye-bye.", "挥手拜拜。", "Bye Bye Goodbye"),

    # ── 走楼梯 / 运动 / 户外 ────────────────────────────
    ("走楼梯", "Go upstairs.", "上楼梯。", ""),
    ("走楼梯", "Go downstairs.", "下楼梯。", ""),
    ("走楼梯", "Go up the steps.", "上台阶。", ""),
    ("走楼梯", "Go down the steps.", "下台阶。", ""),
    ("走楼梯", "Hold the handrail.", "扶着扶手。", ""),
    ("学走路", "Let's take a step.", "我们迈一步。", ""),
    ("和孩子赛跑", "Let's race to the tree.", "我们跑到那棵树。", ""),
    ("去游泳", "Let's get in the water.", "我们下水啦。", ""),

    # ── 颜色 / 天气 / 情绪 ──────────────────────────────
    ("认识颜色", "Find something red.", "找找红色的东西。", ""),
    ("认识颜色", "Find something blue.", "找找蓝色的东西。", ""),
    ("认识颜色", "Find something yellow.", "找找黄色的东西。", "I See Something Blue"),
    ("认识颜色", "Find something green.", "找找绿色的东西。", ""),
    ("认识颜色", "Find something black.", "找找黑色的东西。", ""),
    ("认识颜色", "Find something white.", "找找白色的东西。", ""),
    ("认识颜色", "I see something blue.", "我看到蓝色的东西。", "I See Something Blue"),
    ("天气", "Is it sunny today?", "今天是晴天吗？", "How's the Weather"),
    ("天气", "Is it rainy today?", "今天下雨吗？", "How's the Weather"),
    ("表达不同意", "Go away, rain.", "雨走开。", "Rain Rain Go Away"),
    ("表达爱意", "I love you.", "我爱你。", "Peek-a-boo, I Love You!"),
    ("捉迷藏", "Peek-a-boo!", "躲猫猫。", "Peek-a-boo, I Love You!"),
    ("捉迷藏", "Where are you?", "你在哪儿呀？", "Hide and Seek"),
    ("捉迷藏", "I found you!", "我找到你啦。", "Hide and Seek"),
    ("基本互动", "Daddy wants to play.", "爸爸想跟你玩。", "Rain Rain Go Away"),
]

# 单词动宾粘连的修复：键是去空格小写后的形式，值是正确的写法。
# 只在 tpr.csv 生成阶段用，不进语料。
OCR_FIX = {
    # ROWS 是手工誊写的，正常不会被触发；留着是防以后有人直接贴原始 PDF 文本进来
    "yourthings": "your things", "yourtoes": "your toes", "yourfeet": "your feet",
    "yourface": "your face", "yourteeth": "your teeth", "yourhead": "your head",
    "yourelbow": "your elbow", "yourearlobe": "your earlobe", "yourarmpit": "your armpit",
    "yourwaist": "your waist", "yourfingers": "your fingers",
    "pointyour": "point your", "crossyour": "cross your", "scrunchup": "scrunch up",
    "giggleand": "giggle and", "rollup": "roll up", "putonyour": "put on your",
    "tidyupyour": "tidy up your", "belly botton": "belly button", "thedishes": "the dishes",
    "the bal ": "the ball ", "paer": "paper",
}

CJK_FIX = str.maketrans({
    "⾛": "走", "⼤": "大", "⼩": "小", "⼿": "手", "⼀": "一", "⽿": "耳",
    "⽯": "石", "⼑": "刀", "⾷": "食", "⾜": "足", "⼼": "心", "⾯": "面",
})


# 儿歌镜像：PDF 里写明「这句出自哪首歌」的，除了进日常场景，再挂一份到儿歌场景。
# 这是把「儿歌语料不够」补到点子上的唯一办法——只有落在歌名底下，
# 妈妈点那首歌时才会拿到它。key 是去重键（同 dedupe_key）。
ALSO_SONG = {
    "areyouhungry": "Are You Hungry?",
    "imfull": "Are You Hungry?",
    "yumyum": "Are You Hungry?",
    "peekaboo": "Peek-a-boo, I Love You!",
    "iloveyou": "Peek-a-boo, I Love You!",
    "brushyourteeth": "This Is the Way We Go to Bed",
}


def dedupe_key(en):
    """去重键：只留字母数字，压成小写。'Clap your hands!' 与 'clap  your hands' 视为同一条。"""
    return re.sub(r"[^a-z0-9]+", "", en.lower())


def age_for(en):
    """按词数分档。TPR 是祈使句，越长越难跟。"""
    n = len(re.findall(r"[A-Za-z']+", en))
    if n <= 3:
        return "12-24m"
    if n <= 6:
        return "24-36m"
    return "3-6y"


# 补齐「给选择」这一轮。
#
# 两份 PDF 里一句问句都没有——它们本来就是指令表。页面的 5 轮结构里，
# 「给选择」只能去同标签的其他场景借，而标签是粗的：实测「TPR 动作游戏」
# 会借到「Are you ready to take a bath?」（因为它和 "Balance on one leg"
# 同归在 instruction 下），「玩球」会借到「Can you copy me? Lalala!」。
# 一个满场跑跳的场景里冒出"要不要洗澡"，读起来就是 bug。
#
# 所以这 5 个场景各补两三句贴着它自己内容走的二选一/是非问句。
# 这些句子**不是 PDF 原文**，是照场景里已有的指令反推的（jump → 你想跳还是踏步），
# source 单独标成「TPR指令（补充问句）」，将来要审能一眼分开。
# 其余 60 多个借句场景不动——那是这个库原来的结构问题，不归这批数据管。
CHOICE = [
    (S_MOVE, "Do you want to jump or march?", "你想跳还是踏步？"),
    (S_MOVE, "Should we go fast or slow?", "我们快一点还是慢一点？"),
    (S_MOVE, "Can you hop on one foot?", "你能单脚跳吗？"),

    (S_BALL, "Do you want to roll the ball or throw it?", "你想滚球还是扔球？"),
    (S_BALL, "Whose turn is it, yours or mine?", "轮到谁了，你还是我？"),

    (S_FACE, "Which face shall we make, happy or silly?", "我们做哪个表情，开心的还是搞怪的？"),
    # 不用 "Can you make a funny face?"：这一轮正好会和本场景的
    # "Make a funny face." 撞脸，同一屏里出现两句几乎一样的话。
    (S_FACE, "Do you want to make faces in the mirror?", "我们对着镜子做鬼脸好不好？"),

    (S_ANIMAL, "Do you want to be a cat or a dog?", "你想当小猫还是小狗？"),
    (S_ANIMAL, "Which animal shall we be, a duck or a frog?", "我们当哪个动物，鸭子还是青蛙？"),
    (S_ANIMAL, "Can you hop like a frog?", "你能像青蛙一样跳吗？"),

    ("认识身体部位", "Do you want to start with your head or your toes?", "你想从头还是从脚趾开始？"),
    ("认识身体部位", "Can you find your tummy for me?", "你能帮我找到你的小肚子吗？"),
]


# 场景 → 主题标签。至少要命中 GROUP_BY_TAG 里的一组，
# 否则页面上兜底会掉到 generic，第 4/5 轮拿不到贴题的套话。
SCENE_TAG = {
    S_MOVE: "movement, instruction, listening",
    S_BALL: "play, toys, movement",
    S_FACE: "emotion, interaction, play",
    S_ANIMAL: "play, movement, toys",
    "认识身体部位": "body, instruction, movement",
    "认识颜色": "cognitive, counting, play",
    "洗香香": "bath, hygiene, body",
    "洗头": "bath, hygiene",
    "洗衣服": "routine, tidy",
    "洗手": "bath, hygiene",
    "洗脸（儿童版）": "bath, hygiene",
    "刷牙": "hygiene, teeth",
    "梳头发": "hygiene, grooming",
    "剪指甲": "hygiene, grooming",
    "穿衣服": "dressing, self-care",
    "吃饭": "food, mealtime",
    "吃水果": "food, mealtime",
    "喝牛奶": "food, drink",
    "上厕所": "potty, self-care",
    "换尿布": "diaper, care",
    "收拾屋子": "routine, tidy",
    "做家务": "routine, tidy, cooperation",
    "洗碗": "routine, tidy",
    "说晚安": "sleep, bedtime",
    "睡觉": "sleep, bedtime",
    "睡午觉": "sleep, nap",
    "起床": "morning-routine, routine",
    "基本互动": "interaction, social, instruction",
    "出去玩": "outdoor, transition",
    "坐电梯": "outdoor, transport",
    "看电视": "daily, rules",
    "走楼梯": "movement, safety",
    "学走路": "movement, body",
    "和孩子赛跑": "movement, outdoor",
    "去游泳": "outdoor, body",
    "天气": "daily, outdoor",
    "表达不同意": "emotion, disagreement",
    "表达爱意": "emotion, affection",
    "捉迷藏": "peekaboo, play, interaction",
    # 儿歌场景：TPR 里 PDF 写明出自这首儿的，镜像一份挂到歌上
    "Are You Hungry?": "food, mealtime",
    "Peek-a-boo, I Love You!": "peekaboo, interaction, affection",
    "This Is the Way We Go to Bed": "sleep, bedtime, routine",
}


def main():
    seen, out, dropped = set(), [], []
    # 两份 PDF 的原文 + 补齐的问句一起过同一套清洗/去重。
    # 只有 PDF 原文会被 ALSO_SONG 镜像到儿歌——补的句子本来就挂在日常场景下。
    work = ([(s, e, c, g, "TPR指令（网盘）") for s, e, c, g in ROWS] +
            [(s, e, c, "", "TPR指令（补充问句）") for s, e, c in CHOICE])
    for scene, en, cn, song, src in work:
        en = en.translate(CJK_FIX).strip()
        for bad, good in OCR_FIX.items():
            if bad in en.lower():
                en = re.sub(re.escape(bad), good, en, flags=re.I)
        en = re.sub(r"\s+", " ", en).strip()
        if not re.match(r"^[A-Za-z]", en):
            dropped.append((en, "英文不像英文"))
            continue
        k = dedupe_key(en)
        if k in seen:
            dropped.append((en, "重复"))
            continue
        seen.add(k)
        if scene not in SCENE_TAG:
            raise SystemExit(f"场景没配标签: {scene}")
        out.append({
            "scene": scene,
            "en_sentence": en,
            "cn_intent": cn,
            "age_band": age_for(en),
            "theme_tags": SCENE_TAG[scene] + ", tpr",
            "source": src,
            "song": song,
        })
        target = ALSO_SONG.get(k)
        if target:
            out.append({
                "scene": target,
                "en_sentence": en,
                "cn_intent": cn,
                "age_band": age_for(en),
                "theme_tags": SCENE_TAG[target] + ", tpr",
                "source": "TPR指令（网盘·儿歌）",
                "song": song or target,
            })

    with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["scene", "en_sentence", "cn_intent",
                                          "age_band", "theme_tags", "source", "song"])
        w.writeheader()
        w.writerows(out)

    from collections import Counter
    print(f"原始 {len(ROWS)} 条 → 入池 {len(out)} 条，丢弃 {len(dropped)} 条")
    for en, why in dropped:
        print(f"  丢 {why}: {en}")
    print("\n按场景:")
    for k, v in Counter(r["scene"] for r in out).most_common():
        print(f"  {k:12s} {v:3d}")
    print("\n按年龄:", dict(Counter(r["age_band"] for r in out)))
    print(f"\n→ {OUT}")


if __name__ == "__main__":
    main()
