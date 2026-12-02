import java.util.*;

/** In-memory teaching model. No card numbers, credentials or external payment calls. */
public final class PaymentEngine {
    public record Event(String id, String paymentId, String type, long cents, int sequence) {}
    private record Replay(String fingerprint, Event event) {}
    public static final class Payment {
        final String id, merchant, channel, day;
        final long requested;
        long captured, refunded, disputed, settled;
        String state = "CREATED";
        Payment(String id, String merchant, String channel, String day, long amount) {
            this.id=id; this.merchant=merchant; this.channel=channel; this.day=day; this.requested=amount;
        }
        long net() { return captured-refunded-disputed; }
    }
    private final Map<String, Payment> payments = new LinkedHashMap<>();
    private final Map<String, Replay> replays = new HashMap<>();
    private final List<Event> events = new ArrayList<>();
    public synchronized Payment create(String id, String merchant, String channel, String day, long cents) {
        if (id.isBlank() || merchant.isBlank() || channel.isBlank() || cents <= 0 || cents > 100_000_000L || payments.containsKey(id))
            throw new IllegalArgumentException("Invalid or duplicate payment");
        var p=new Payment(id,merchant,channel,day,cents); payments.put(id,p); return p;
    }
    /** Idempotency is global to this engine instance. Failed requests do not reserve keys. */
    public synchronized Event apply(String key, String id, String type, long cents) {
        if (key.isBlank()) throw new IllegalArgumentException("Missing idempotency key");
        String fingerprint=id+"|"+type+"|"+cents;
        var prior=replays.get(key);
        if(prior!=null) {
            if(!prior.fingerprint().equals(fingerprint)) throw new IllegalArgumentException("Idempotency conflict");
            return prior.event();
        }
        var p=payments.get(id);
        if(p==null) throw new IllegalArgumentException("Unknown payment");
        switch(type) {
            case "AUTHORIZE" -> { require(p.state.equals("CREATED") && cents==p.requested); p.state="AUTHORIZED"; }
            case "DECLINE" -> { require(p.state.equals("CREATED") && cents==p.requested); p.state="DECLINED"; }
            case "CAPTURE" -> { require(p.state.equals("AUTHORIZED") && cents>0 && cents<=p.requested); p.captured=cents; p.state="CAPTURED"; }
            case "VOID" -> { require(p.state.equals("AUTHORIZED") && cents==0); p.state="VOIDED"; }
            case "REFUND" -> { require(p.state.equals("CAPTURED") && cents>0 && cents<=p.net()); p.refunded+=cents; }
            case "CHARGEBACK" -> { require(p.state.equals("CAPTURED") && cents>0 && cents<=p.net()); p.disputed+=cents; }
            case "SETTLE" -> { require(p.state.equals("CAPTURED") && cents==p.net() && cents>=0); p.settled=cents; p.state="SETTLED"; }
            default -> throw new IllegalArgumentException("Unknown operation");
        }
        var e=new Event("EV-%06d".formatted(events.size()+1),id,type,cents,events.size()+1);
        events.add(e); replays.put(key,new Replay(fingerprint,e)); return e;
    }
    private static void require(boolean condition) { if(!condition) throw new IllegalStateException("Invalid state or amount"); }
    public synchronized List<Event> events() { return List.copyOf(events); }
    public synchronized List<Payment> payments() { return List.copyOf(payments.values()); }
}
