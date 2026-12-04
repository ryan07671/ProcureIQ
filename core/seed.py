from copy import deepcopy

def seed():
    return {'version':1,'revision':0,'vendors':[
        {'id':'V-001','name':'Northstar Freight LLC','tax':'91-1234567','bank':'4821','status':'APPROVED','verification':'Synthetic master record','pending_bank':None},
        {'id':'V-002','name':'Blue Ridge Transport LLC','tax':'92-7654321','bank':'7310','status':'PENDING','verification':'Awaiting independent review','pending_bank':None},
        {'id':'V-003','name':'Summit Supply LLC','tax':'93-1234567','bank':'9950','status':'APPROVED','verification':'Synthetic master record','pending_bank':None}],
        'obligations':[
        {'id':'PO-1001','shipment':'ATL-1001','vendor':'V-001','currency':'USD','base':'1800.00','limit':'1800.00','delivered':True,'hours':0,'kind':'freight'},
        {'id':'PO-1002','shipment':'ATL-0084','vendor':'V-001','currency':'USD','base':'2400.00','limit':'2800.00','delivered':True,'hours':7,'kind':'freight'},
        {'id':'PO-1003','shipment':'ATL-1003','vendor':'V-002','currency':'USD','base':'1500.00','limit':'1500.00','delivered':True,'hours':0,'kind':'freight'},
        {'id':'PO-1004','shipment':'ATL-1004','vendor':'V-001','currency':'USD','base':'950.00','limit':'950.00','delivered':True,'hours':0,'kind':'freight'},
        {'id':'PO-1005','shipment':'ATL-1005','vendor':'V-003','currency':'USD','base':'1000.00','limit':'1000.00','delivered':True,'hours':0,'kind':'goods','lines':[{'description':'Industrial filters','quantity':10,'unit_price':'100.00','received':10}]},
        {'id':'PO-1006','shipment':'ATL-1006','vendor':'V-001','currency':'USD','base':'1000.00','limit':'1000.00','delivered':True,'hours':0,'kind':'freight'}],
        'cases':[],'events':[],'outbox':[], 'policies':[{'version':1,'name':'Freight & goods v1','percent':'0.00','absolute':'0.00','free_hours':2,'detention_rate':'50.00','detention_cap':'250.00','approval_threshold':'50000.00','status':'PUBLISHED'}], 'proposals':[], 'feedback':[], 'eval':None}
