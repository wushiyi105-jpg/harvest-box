"""产品配置：文案、字段、样例和主题只在这里改。"""
from typing import Any

PRODUCT: dict[str, Any] = {
  "name": "Harvest Box",
  "scope": "local",
  "slug": "harvest-box",
  "pkg": "harvest_box",
  "cn": "周箱分配",
  "kicker": "本周装箱 · 实收与缺口",
  "headline": "今天少两筐菜，先知道哪一箱要换。",
  "deck": "把本周实收、客户箱型和暂停/忌口放在同一张台面上。先扣库存，再按规则替换，最后打印能带走的拣货单。",
  "action": "打开本周装箱",
  "steps": [
    "登记实收",
    "核对订单",
    "处理替换",
    "确认拣货"
  ],
  "fields": [
    {
      "name": "customers",
      "label": "客户（name,box,paused）",
      "rows": 9
    },
    {
      "name": "boxes",
      "label": "箱型内容（box,veg,kg）",
      "rows": 5
    },
    {
      "name": "stock",
      "label": "实收（veg,kg）",
      "rows": 4
    }
  ],
  "sample": {
    "customers": "name,box,paused\n陈家,V1,no\n李家,V1,no\n王家,V1,no\n赵家,V1,no\n周家,V1,no\n吴家,V2,no\n郑家,V2,no\n孙家,V2,yes",
    "boxes": "box,veg,kg\nV1,胡萝卜,1\nV1,土豆,2\nV2,胡萝卜,2\nV2,土豆,2",
    "stock": "veg,kg\n胡萝卜,7\n土豆,16"
  },
  "theme": {
    "bg": "#eef0e5",
    "surface": "#fffdf5",
    "ink": "#24301f",
    "muted": "#68705b",
    "line": "#d6d6bf",
    "accent": "#3f7135",
    "accent2": "#b96c2b",
    "radius": "8px",
    "font": "system-ui, sans-serif",
    "serif": "Georgia, serif"
  },
  "layout": "board"
}
