from pathlib import Path
import re
D=Path(__file__).resolve().parent;s=(D.parent/'r118c4r_stock_chain/stock.cpp').read_text()
# Promote all primal scalar types; keep original branch algebra, not a tolerance merge.
s=re.sub(r'(?<!long )\bdouble\b','long double',s)
# Promote literal products to long double where source was double, keep code order.
s=s.replace('std::clamp(mu,Jet(-1.),Jet(1.))','std::clamp(mu,Jet(-1.L),Jet(1.L))')
(D/'wide.cpp').write_text(s)
