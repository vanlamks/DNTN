from decimal import Decimal
import pytest
from src.finance.overdue import overdue_amount

@pytest.mark.parametrize('days,rate,total', [(0,'0','1000'),(1,'0.05','1050'),(29,'0.05','1050'),(30,'0.10','1100'),(31,'0.10','1100'),(365,'0.10','1100')])
def test_boundary(days,rate,total):
    result=overdue_amount(1000,days)
    assert result['rate']==Decimal(rate)
    assert result['total']==Decimal(total)

@pytest.mark.parametrize('principal,days', [(-1,1),(100,-1),(100,1.2),('nan',5),('Infinity',6)])
def test_invalid(principal,days):
    with pytest.raises(ValueError):overdue_amount(principal,days)
