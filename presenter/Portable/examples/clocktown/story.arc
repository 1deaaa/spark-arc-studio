# 停钟之夜
[报时员]
钟停在十一点五十九分。城里的每一扇门，都在等同一分钟。
<choice>
  <opt text="去公会交信">
    [旁白]
    柜台里的人连夜白了头。
    @next 失物公会
  </opt>
  <opt text="打开钟楼暗门">
    [旁白]
    门后传来另一个自己的敲门声。
    @next 黄铜锁
  </opt>
  <opt text="赶去守桥">
    [城卫]
    撑过这一波。别叫他们碰到桥上的孩子。
    @next 守桥
  </opt>
  <opt text="开门营业">
    [面包师]
    今晚不收钱。有人拿明天来换一块面包。
    @next 面包房
  </opt>
  <opt text="派出援军">
    [参谋]
    两支队伍，三盏信号灯。你确定吗？
    @next 北门
  </opt>
  <opt text="走进雾巷">
    [旁白]
    风在巷口掷了一枚看不见的硬币。
    @next 雾巷
  </opt>
</choice>

# 失物公会
@meta once_key:letter_paid
@meta conditions:{"var":"letter","op":">=","value":1}
@meta effects:[{"key":"letter","op":"add","value":-1},{"key":"coin","op":"add","value":5}]
[柜员]
这是我年轻时寄给自己的信。五枚银币，说好的。
@act notice:已交信
<choice>
  <opt text="再敲一次柜台">
    [旁白]
    他翻到盖过印的那一页。
    @next 失物公会
  </opt>
  <opt text="收下银币">
    [旁白]
    银币还是热的。
  </opt>
</choice>

# 黄铜锁
@meta trigger_event:拨对三枚齿轮
@meta effects:{"key":"door","value":1}
[旁白]
光从钥匙孔里涌出来，门开的那边已是清晨。
@act light:main

# 守桥
@meta trigger_event:击退守桥敌军
@meta once_key:bridge_safe
@meta effects:{"key":"evacuated","op":"add","value":6}
[城卫]
六个孩子，一个也没少。
@act notice:桥头已清空

# 面包房
@meta conditions:{"var":"bread","op":">=","value":1}
@meta effects:[{"key":"bread","op":"add","value":-1},{"key":"days","op":"add","value":1}]
[面包师]
我把明天装进了玻璃罐。
<choice>
  <opt text="再接一位客人">
    [旁白]
    排队的人朝前走了一步。
    @next 面包房
  </opt>
  <opt text="打烊">
    [旁白]
    橱窗映出第一道晨光。
  </opt>
</choice>

# 北门
@meta conditions:{"all":[{"var":"squads","op":">=","value":2},{"var":"beacons","op":">=","value":3}]}
@meta trigger_event:确认调兵
@meta effects:[{"key":"squads","op":"add","value":-2},{"key":"north","value":1}]
[参谋]
山脊上的火连成一条线。北门守住了。
@act light:main

# 雾巷
@meta trigger_event:遇见卖伞人
@meta effects:{"key":"umbrella","op":"add","value":1}
[卖伞人]
拿着。雨要从地上往天上落了。
@act notice:获得纸伞
