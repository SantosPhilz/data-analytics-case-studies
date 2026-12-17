"""Build the portfolio Excel workbook: pip install xlsxwriter; run with CSV path."""
import argparse
import csv
from collections import defaultdict
from datetime import datetime
import xlsxwriter

def build(csv_path, output):
    with open(csv_path, newline='', encoding='utf-8') as stream:
        src=list(csv.DictReader(stream))
    metrics=("orders","delivered","on_time","revenue_cents")
    raw=[(datetime.strptime(x["month"], "%Y-%m"),x["region"],
          *(int(x[k]) for k in metrics)) for x in src]
    if not raw:
        raise ValueError("No fact rows")
    months=sorted({x[0] for x in raw})
    by_month=defaultdict(list)
    for row in raw: by_month[row[0]].append(row)
    if len({x[:2] for x in raw})!=len(raw) or any(
        not 0<=on_time<=delivered<=orders or cents<0
        for _,_,orders,delivered,on_time,cents in raw
    ):
        raise ValueError("Impossible or duplicated monthly metrics")
    with xlsxwriter.Workbook(output) as w:
        title=w.add_format({"bold":True,"font_size":21,"font_color":"#104C44"})
        header=w.add_format({"bold":True,"font_color":"white","bg_color":"#15584F"})
        date=w.add_format({"num_format":"mmm yyyy"})
        pct=w.add_format({"num_format":"0.0%"})
        usd=w.add_format({"num_format":"\"$\"#,##0.00"})
        info=w.add_format({"font_color":"#3E6662","text_wrap":True})
        summary=w.add_worksheet("Dashboard"); fact=w.add_worksheet("Monthly Facts")
        summary.hide_gridlines(2); summary.freeze_panes(5,1)
        fact.freeze_panes(1,2); fact.set_column("A:A",14,date); fact.set_column("B:F",17)
        fact.add_table(0,0,len(raw),5,{"name":"FulfillmentFacts","style":"Table Style Medium 4",
            "columns":[{"header":name} for name in
            ["Month","Region","Orders","Delivered","On Time","Value Cents"]]})
        for i,row in enumerate(raw,1):
            fact.write_datetime(i,0,row[0],date);fact.write_row(i,1,row[1:])
        summary.set_column("A:A",16);summary.set_column("B:G",15)
        summary.merge_range("A1:G1","Fulfillment performance",title)
        summary.merge_range("A2:G2","Synthetic portfolio example • 2025 • 90% on-time target",info)
        summary.merge_range("A3:G3","On-time rate = on-time deliveries ÷ delivered orders. Order value is not booked revenue.",info)
        summary.write_row("A5",["Month","Orders","Delivered","On time","On-time rate","Target","Order value"],header)
        for i,m in enumerate(months,5):
            n=i+1
            r=by_month[m]
            totals=[sum(x[k] for x in r) for k in range(2,6)]
            summary.write_datetime(i,0,m,date)
            for j,col in enumerate(("Orders","Delivered","On Time"),1):
                summary.write_formula(i,j,f'=SUMIF(FulfillmentFacts[Month],A{n},FulfillmentFacts[{col}])',None,totals[j-1])
            rate=totals[2]/totals[1] if totals[1] else '#N/A'
            summary.write_formula(i,4,f'=IF(C{n}=0,NA(),D{n}/C{n})',pct,rate)
            summary.write_number(i,5,.9,pct)
            summary.write_formula(i,6,f'=SUMIF(FulfillmentFacts[Month],A{n},FulfillmentFacts[Value Cents])/100',usd,totals[3]/100)
        chart=w.add_chart({"type":"line"})
        for col,label,color in [(4,"On-time rate","#12675C"),(5,"Target","#9B6444")]:
            chart.add_series({"name":label,"categories":["Dashboard",5,0,4+len(months),0],
                              "values":["Dashboard",5,col,4+len(months),col],"line":{"color":color}})
        chart.set_title({"name":"Monthly on-time delivery"}); chart.set_y_axis({"num_format":"0%","min":0,"max":1})
        chart.set_x_axis({"date_axis":True,"num_format":"mmm"});chart.set_legend({"position":"bottom"})
        summary.insert_chart("A20",chart)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv"); p.add_argument("output")
    a=p.parse_args(); build(a.csv,a.output)
