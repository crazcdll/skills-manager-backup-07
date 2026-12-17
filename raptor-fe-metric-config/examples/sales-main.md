<!-- Raptor 自定义指标配置：用 raptor-fe-metric-config skill 的 preview / apply / verify 读取，修改后请先 preview -->

```raptor-metric
{
  "appkey": "FE_rn_mzg_sales-main",
  "metrics": [
    {
      "name": "HttpRequestSuccessRate",
      "title": "网络成功率",
      "project": "rn_mzg_sales-main",
      "aggMethods": [
        "COUNT",
        "AVG",
        "RECKONCOUNT"
      ],
      "aggSizes": [
        {
          "size": 1,
          "unit": "MIN"
        },
        {
          "size": 1,
          "unit": "HOUR"
        },
        {
          "size": 1,
          "unit": "DAY"
        }
      ],
      "tags": [
        {
          "name": "code",
          "desc": "code",
          "limit": 10000
        },
        {
          "name": "error",
          "desc": "error 信息",
          "limit": 10000
        },
        {
          "name": "url",
          "desc": "url",
          "limit": 10000
        }
      ],
      "owners": [
        "raptor"
      ],
      "source": {
        "appkey": "FE_rn_mzg_sales-main",
        "id": "980727"
      }
    },
    {
      "name": "SeedPageError",
      "title": "【seed】页面异常",
      "project": "rn_mzg_sales-main",
      "aggMethods": [
        "COUNT",
        "AVG",
        "RECKONCOUNT"
      ],
      "aggSizes": [
        {
          "size": 1,
          "unit": "MIN"
        },
        {
          "size": 1,
          "unit": "HOUR"
        },
        {
          "size": 1,
          "unit": "DAY"
        }
      ],
      "tags": [
        {
          "name": "path",
          "desc": "path",
          "limit": 10000
        },
        {
          "name": "errorInfo",
          "desc": "errorInfo",
          "limit": 10000
        }
      ],
      "owners": [
        "raptor"
      ],
      "source": {
        "appkey": "FE_rn_mzg_sales-main",
        "id": "980738"
      }
    },
    {
      "name": "SeedPageLoad",
      "title": "【seed】页面加载",
      "project": "rn_mzg_sales-main",
      "aggMethods": [
        "COUNT",
        "AVG",
        "RECKONCOUNT"
      ],
      "aggSizes": [
        {
          "size": 1,
          "unit": "MIN"
        },
        {
          "size": 1,
          "unit": "HOUR"
        },
        {
          "size": 1,
          "unit": "DAY"
        }
      ],
      "tags": [
        {
          "name": "path",
          "desc": "path",
          "limit": 10000
        }
      ],
      "owners": [
        "raptor"
      ],
      "source": {
        "appkey": "FE_rn_mzg_sales-main",
        "id": "980742"
      }
    },
    {
      "name": "franchisee_launch_timing",
      "title": "【喵掌柜】启动打点节点时间戳",
      "project": "rn_mzg_sales-main",
      "definition": "喵掌柜启动性能打点（RN 层 LaunchMetricsService 上报）。value=节点绝对时间戳(ms)，单一指标+tag 切分：node=t0/seed_blocking_end/first_screen_render/hot_start_enter/hot_page_visible/hot_home_data_refresh_start/hot_home_data_refresh；分段耗时由相邻节点相减计算。口径见 [喵掌柜启动性能打点方案|https://km.sankuai.com/collabpage/2794932456]",
      "unit": "time,ms",
      "aggMethods": [
        "COUNT",
        "RECKONCOUNT",
        "TP10",
        "TP50",
        "TP90",
        "TP95",
        "TP99",
        "TP999"
      ],
      "aggSizes": [
        {
          "size": 1,
          "unit": "DAY"
        },
        {
          "size": 1,
          "unit": "MIN"
        }
      ],
      "combineTags": [
        [
          "node",
          "os"
        ]
      ],
      "distinctCombineTags": [
        [
          "node",
          "os"
        ]
      ],
      "tags": [
        {
          "name": "result",
          "desc": "结果状态（如首页数据刷新成功/失败）",
          "limit": 20
        },
        {
          "name": "path",
          "desc": "热启场景页面路径",
          "limit": 1000
        },
        {
          "name": "node",
          "desc": "打点节点",
          "limit": 50
        },
        {
          "name": "os",
          "desc": "操作系统",
          "limit": 20
        },
        {
          "name": "bundle_name",
          "desc": "bundle名",
          "limit": 20
        },
        {
          "name": "render_type",
          "desc": "首屏渲染口径：exact/approx",
          "limit": 10
        },
        {
          "name": "is_first_launch",
          "desc": "是否首次启动（冷启去重后仅首启上报）",
          "limit": 10
        },
        {
          "name": "launch_type",
          "desc": "启动类型：cold/hot",
          "limit": 10
        }
      ],
      "source": {
        "appkey": "FE_rn_mzg_sales-main",
        "id": "981361"
      }
    },
    {
      "name": "franchisee_launch_duration",
      "title": "【喵掌柜】启动分段耗时",
      "project": "rn_mzg_sales-main",
      "definition": "喵掌柜启动分段耗时（RN 层 LaunchMetricsService 上报，实时看板/告警用）。value=分段耗时(ms)，tag seg 切分：冷启三段(t0_to_seed_blocking_end/seed_blocking_end_to_first_screen_render/t0_to_first_screen_render)在 first_screen_render 成捆上报；热启两段(hot_start_enter_to_hot_page_visible/hot_home_data_refresh_start_to_hot_home_data_refresh)在档位终点上报。绝对时间戳原始点见 franchisee_launch_timing（离线对账用）。口径见 [喵掌柜启动性能打点方案|https://km.sankuai.com/collabpage/2794932456]",
      "unit": "ms",
      "aggMethods": [
        "COUNT",
        "RECKONCOUNT",
        "AVG",
        "TP10",
        "TP50",
        "TP90",
        "TP95",
        "TP99",
        "TP999"
      ],
      "aggSizes": [
        {
          "size": 1,
          "unit": "DAY"
        },
        {
          "size": 1,
          "unit": "MIN"
        }
      ],
      "combineTags": [
        [
          "seg",
          "os"
        ]
      ],
      "distinctCombineTags": [
        [
          "seg",
          "os"
        ]
      ],
      "tags": [
        {
          "name": "result",
          "desc": "首页重拉结果：success/fail（仅热启第二档）",
          "limit": 10
        },
        {
          "name": "path",
          "desc": "热启场景页面路径",
          "limit": 1000
        },
        {
          "name": "os",
          "desc": "操作系统：ios/android",
          "limit": 20
        },
        {
          "name": "seg",
          "desc": "分段口径：t0_to_seed_blocking_end/seed_blocking_end_to_first_screen_render/t0_to_first_screen_render/hot_start_enter_to_hot_page_visible/hot_home_data_refresh_start_to_hot_home_data_refresh",
          "limit": 20
        },
        {
          "name": "render_type",
          "desc": "首屏口径：approx（冷启分段继承）",
          "limit": 10
        },
        {
          "name": "is_first_launch",
          "desc": "是否首次启动",
          "limit": 10
        },
        {
          "name": "launch_type",
          "desc": "启动类型：cold/hot",
          "limit": 10
        }
      ],
      "owners": [
        "sunweiyang"
      ],
      "source": {
        "appkey": "FE_rn_mzg_sales-main",
        "id": "981435"
      }
    }
  ]
}
```
