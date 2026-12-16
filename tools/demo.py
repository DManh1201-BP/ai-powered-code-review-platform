"""Render a local demo from synthetic data without accessing GitHub or credentials."""

from pathlib import Path


def render():
    html = Path("app/index.html").read_text(encoding="utf-8")
    return (
        html.replace("Review Desk</h1>", "Review Desk · Demo</h1>")
        .replace(
            "<script>",
            """<script>
 const sample = [1,2,3,4].map((id,i)=>({id,repo:'demo/cart',number:42-i,sha:'abc1122',date:'2026-12-'+(16-i),tokens:0,cost:0,seconds:3,llm_error_rate:0,severity:{low:i+1,medium:i},category:{style:i+1,logic:i},status:{posted:i+1+i}}))
 const fixture = {summary:'Dữ liệu minh họa · Review #42',findings:[{id:'1',title:'F401 · Import không sử dụng',file:'cart.py',line_start:1,description:'Module os không được sử dụng.',suggestion:'Xóa dòng import os.',status:'posted'}]}
 window.fetch=async path=>({ok:true,json:async()=>path==='/api/reviews'?sample:fixture})
 """,
        )
        .replace(
            "</script>",
            "document.querySelector('form').style.display='none';load().then(()=>show(sample[0]))</script>",
        )
    )


if __name__ == "__main__":
    Path(".tools").mkdir(exist_ok=True)
    Path(".tools/demo.html").write_text(render(), encoding="utf-8")
