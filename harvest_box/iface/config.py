"""产品配置：文案、字段、样例和主题只在这里改。"""

PRODUCT = {
  "name": "Harvest Box",
  "scope": "local",
  "slug": "harvest-box",
  "pkg": "harvest_box",
  "cn": "周箱分配",
  "kicker": "每周分箱与装箱单",
  "headline": "今天少两筐菜，先知道哪一箱要换。",
  "deck": "导入客户、箱型与当天实收；暂停户不占库存，缺菜按规则替换，每箱清单可直接打印。",
  "action": "生成装箱单",
  "steps": [
    "登记实收与订单",
    "按箱型分配",
    "打印拣货清单"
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
    "bg": "#f1f0e4",
    "surface": "#fffdf1",
    "ink": "#28331f",
    "muted": "#69715e",
    "line": "#d8d4bd",
    "accent": "#4e7a35",
    "accent2": "#9a641f",
    "radius": "8px",
    "font": "system-ui, sans-serif",
    "serif": "Georgia, serif"
  },
  "layout": "split"
}
