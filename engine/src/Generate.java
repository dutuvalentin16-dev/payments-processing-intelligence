import java.nio.file.*;
import java.io.*;
import java.time.*;
import java.util.*;

/** Stable fixture; all merchant names and transaction IDs are fictional. */
public final class Generate {
    static final String[] MERCHANTS={"Atlas Market","Nova Studio","Orbit Travel","Cedar Home","Harbor Goods","Peak Digital"};
    static final String[] CHANNELS={"E-commerce","In-store","Subscription"};
    public static void main(String[] args) throws Exception {
        Path out=Path.of(args[0]); Files.createDirectories(out);
        var rng=new Random(42); var engine=new PaymentEngine();
        for(int i=1;i<=1800;i++) {
            String id="PAY-%05d".formatted(i); String day=LocalDate.of(2026,1,1).plusDays((i-1)/20).toString();
            long amount=500+rng.nextInt(49501); var p=engine.create(id,MERCHANTS[rng.nextInt(MERCHANTS.length)],CHANNELS[rng.nextInt(3)],day,amount);
            if(rng.nextInt(100)<9) { engine.apply(id+"-d",id,"DECLINE",amount); continue; }
            engine.apply(id+"-a",id,"AUTHORIZE",amount);
            if(rng.nextInt(100)<4){ engine.apply(id+"-v",id,"VOID",0);continue; }
            long capture=rng.nextInt(100)<5?amount*4/5:amount;
            engine.apply(id+"-c",id,"CAPTURE",capture);
            if(rng.nextInt(100)<9)engine.apply(id+"-r",id,"REFUND",Math.max(1,capture/4));
            if(rng.nextInt(100)<2)engine.apply(id+"-cb",id,"CHARGEBACK",Math.max(1,p.net()/2));
            if(rng.nextInt(100)>=5)engine.apply(id+"-s",id,"SETTLE",p.net());
        }
        try(var w=Files.newBufferedWriter(out.resolve("payments.csv"))) {
            w.write("id,merchant,channel,day,requested,captured,refunded,disputed,settled,state\n");
            for(var p:engine.payments()) w.write(String.join(",",p.id,p.merchant,p.channel,p.day,""+p.requested,""+p.captured,""+p.refunded,""+p.disputed,""+p.settled,p.state)+"\n");
        }
        try(var w=Files.newBufferedWriter(out.resolve("events.csv"))) {
            w.write("id,payment_id,type,cents,sequence\n");
            for(var e:engine.events())w.write(String.join(",",e.id(),e.paymentId(),e.type(),""+e.cents(),""+e.sequence())+"\n");
        }
        try(var w=Files.newBufferedWriter(out.resolve("settlements.csv"))) {
            w.write("reference,payment_id,amount_cents\n"); int i=0;
            for(var p:engine.payments())if(p.state.equals("SETTLED")) {
                i++; if(i%97==0)continue; // missing expected payment
                long amount=p.settled+(i%113==0?123:0); // deliberate mismatch
                w.write("ST-%05d,%s,%d\n".formatted(i,p.id,amount));
                if(i%251==0)w.write("ST-D%05d,%s,%d\n".formatted(i,p.id,p.settled)); // duplicate
            }
            w.write("ST-ORPHAN,PAY-UNKNOWN,4200\n");
        }
    }
}
