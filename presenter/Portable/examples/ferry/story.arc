# 最后一张船票
@meta effects:{"op":"set","key":"tickets","value":1}
[守渡人]
河上只剩一班船。票背面，有人写着你的名字。
@next 检票口

# 检票口
@meta once_key:ticket_checked
@meta conditions:{"var":"tickets","op":">=","value":1}
@meta effects:{"key":"tickets","op":"add","value":-1}
[守渡人]
过了这道门，就不能回头了。
<choice>
  <opt text="把票交给妹妹">
    [黎音]
    到了对岸，记得给我点一盏灯。
    @next 对岸
  </opt>
  <opt text="自己上船">
    [黎音]
    我走了。你别等。
    @next 江心
  </opt>
</choice>

# 对岸
@meta trigger_event:ferry_arrived
@meta conditions:{"var":"tickets","op":"==","value":0}
@meta effects:{"key":"rescued","op":"add","value":1}
[旁白]
对岸亮起了一盏灯。
@act light:main

# 江心
@meta trigger_event:ferry_arrived
[旁白]
江上只剩船桨声。
