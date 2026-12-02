public final class EngineTest {
    static int checks=0;
    static void check(boolean ok){checks++;if(!ok)throw new AssertionError("Check "+checks);}
    static void rejects(Runnable r){boolean thrown=false;try{r.run();}catch(IllegalArgumentException|IllegalStateException e){thrown=true;}check(thrown);}
    public static void main(String[] args){
        var e=new PaymentEngine();var p=e.create("p","Synthetic","E-commerce","2026-01-01",10000);
        rejects(()->e.create("p","Synthetic","E-commerce","2026-01-01",10000));
        rejects(()->e.create("zero","Synthetic","E-commerce","2026-01-01",0));
        rejects(()->e.apply("bad","p","CAPTURE",5000));
        var a=e.apply("a","p","AUTHORIZE",10000);check(e.apply("a","p","AUTHORIZE",10000).equals(a));check(e.events().size()==1);
        rejects(()->e.apply("a","p","AUTHORIZE",9000));rejects(()->e.apply("x","p","CAPTURE",10001));
        e.apply("c","p","CAPTURE",8000);check(p.captured==8000);rejects(()->e.apply("c2","p","CAPTURE",1));
        e.apply("r","p","REFUND",2000);e.apply("r2","p","REFUND",1000);check(p.net()==5000);
        rejects(()->e.apply("r3","p","REFUND",5001));e.apply("cb","p","CHARGEBACK",500);check(p.net()==4500);
        rejects(()->e.apply("s","p","SETTLE",4499));e.apply("s","p","SETTLE",4500);check(p.state.equals("SETTLED"));check(p.settled==4500);
        rejects(()->e.apply("after","p","REFUND",1));check(e.apply("s","p","SETTLE",4500).cents()==4500);check(e.events().size()==6);
        var d=e.create("d","Synthetic","In-store","2026-01-01",100);e.apply("d","d","DECLINE",100);check(d.state.equals("DECLINED"));rejects(()->e.apply("da","d","AUTHORIZE",100));
        var v=e.create("v","Synthetic","Subscription","2026-01-01",100);e.apply("va","v","AUTHORIZE",100);e.apply("vv","v","VOID",0);check(v.state.equals("VOIDED"));rejects(()->e.apply("vc","v","CAPTURE",100));
        rejects(()->e.apply("","v","VOID",0));rejects(()->e.apply("unknown","unknown","AUTHORIZE",1));
        System.out.println("Java engine: "+checks+" checks passed");
    }
}
