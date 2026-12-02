"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。

样带工作流路由必须排在通用资源路由之前，否则 /api/census-transect/...
会被通用的 /api/{module}/{entry_id} 模式抢先匹配。
"""
from __future__ import annotations

from app.routers import census_transect, resource, cross_module

ROUTERS = [census_transect, resource, cross_module]
