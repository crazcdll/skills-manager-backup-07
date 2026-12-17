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
    }
  ]
}
```
