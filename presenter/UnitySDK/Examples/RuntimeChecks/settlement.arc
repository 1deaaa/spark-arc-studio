# 站台
@meta conditions:{"once":"station"}
@meta once_key:station
@meta effects:[{"op":"add","key":"tickets","value":1}]
[旁白]
要进站吗？
<choice>
  <opt text="进站">
    [检票员]
    请出示车票。
    <choice>
      <opt text="出示">
        [旁白]
        闸门开了。
        @act cue:gate
      </opt>
    </choice>
    [旁白]
    绿灯亮了。
    @act cue:green
  </opt>
  <opt text="走侧门">
    [旁白]
    从侧门直接上车。
    @act cue:side
    @next 车厢
  </opt>
</choice>
[旁白]
请沿白线候车。
@act cue:platform

# 车厢
@meta conditions:{"all":[{"played":"station"},{"var":"tickets","op":"==","value":1}]}
@meta once_key:train
@meta effects:[{"op":"add","key":"rides","value":1}]
[旁白]
列车启动了。
@act cue:train
