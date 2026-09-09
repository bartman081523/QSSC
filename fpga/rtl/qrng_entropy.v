// qrng_entropy.v — on-FPGA random-number generator from AD7616 LSB noise.
//
// The 16-bit AD7616 sampling a DARK (unpumped) detector channel delivers a
// noise floor whose least-significant bits come from classical analog noise
// on the TIA front end -- Johnson/thermal noise of the Rf feedback resistor
// plus ADC quantization dither -- and are effectively independent between
// samples at the ~100 us scan period (the TIA thermal time constant is
// ~6 us; HARDWARE_DESIGN.md §15E). A dark channel carries no photocurrent,
// so there is NO shot-noise component: shot noise dominates Johnson noise
// only on pumped channels above ~52 nA photocurrent (I > 2kT/(q*Rf),
// Rf = 1 MOhm). This module streams those LSBs through a von-Neumann
// extractor
//   pair (b0,b1):  01 -> 0,  10 -> 1,  00 / 11 -> discard
// i.e. the FIRST sample's LSB is the output bit (canonical von-Neumann,
// bit-exact with the Python mirror qssc.crypto.von_neumann_extract), and
// packs the debiased bits into W-bit words exposed to the command parser
// via the READ_RNG verb.
//
// This is a *physical* entropy source -- the bits come from real analog
// noise on the ADC front end -- unlike the Qiskit `qrand` algorithm, which
// is a simulated Hadamard coin flip (qc.h ; qc.measure). The 1 kHz lock-in
// mod_sync is intentionally NOT used here: entropy is harvested from a
// quiescent channel with the microwave modulation off, so the LSB noise is
// broadband thermal noise, not the lock-in signal.
//
// Top-level wiring (adc_reader RNG_SITE dark channel -> here ->
// command_parser READ_RNG verb) landed together with the verb; see issue
// #47 for the audit trail. The Python SimulatedFPGA mirrors this pipeline
// so the same host code drives both.
module qrng_entropy #
(
    parameter W = 32                       // output word width (bits)
) (
    input  wire             clk,
    input  wire             rst,
    // one AD7616 sample stream -- a dark detector channel = entropy source.
    input  wire [15:0]      adc_data,
    input  wire             adc_valid,    // one-cycle strobe per fresh sample
    // control / status from the command parser
    input  wire             harvest_en,   // 1 = keep harvesting LSBs
    input  wire             flush,        // 1-cycle pulse: drop the partial
                                          // pair/word so the next delivered
                                          // word is built ONLY from
                                          // post-flush samples (keeps the
                                          // kept <= raw/2 audit invariant
                                          // per READ_RNG request)
    output wire [W-1:0]     rng_word,     // latest debiased W-bit word
    output wire             rng_valid,    // pulse: a fresh word is ready
    output wire [15:0]      bits_harvested,// running count of kept bits
    output wire [15:0]      samples_seen  // running count of raw samples
);
    // von-Neumann extractor state: consume LSB pairs of successive samples.
    reg        have_first;
    reg        first_bit;
    reg [W-1:0] shift;
    reg [$clog2(W+1)-1:0] bit_cnt;
    reg [W-1:0] word_q;
    reg        valid_q;
    reg [15:0] harvested_cnt;
    reg [15:0] samples_cnt;

    wire lsb = adc_data[0];

    always @(posedge clk) begin
        if (rst) begin
            have_first    <= 1'b0;
            first_bit     <= 1'b0;
            shift         <= {W{1'b0}};
            bit_cnt       <= {$clog2(W+1){1'b0}};
            word_q        <= {W{1'b0}};
            valid_q       <= 1'b0;
            harvested_cnt <= 16'd0;
            samples_cnt   <= 16'd0;
        end else begin
            valid_q <= 1'b0;                  // default: no new word this cycle
            if (flush) begin
                // drop the partial pair + word-in-progress; the next word is
                // built purely from samples counted AFTER this pulse, so
                // kept <= floor(samples_delta / 2) always holds for a
                // READ_RNG reply. samples_cnt keeps running (raw = delta).
                have_first <= 1'b0;
                first_bit  <= 1'b0;
                shift      <= {W{1'b0}};
                bit_cnt    <= {$clog2(W+1){1'b0}};
            end else if (harvest_en && adc_valid) begin
                samples_cnt <= samples_cnt + 16'd1;
                if (!have_first) begin
                    first_bit  <= lsb;
                    have_first <= 1'b1;
                end else begin
                    // a complete pair (first_bit, lsb) is in hand
                    if (first_bit != lsb) begin
                        // 01 -> 0, 10 -> 1 : the output bit is the FIRST
                        // sample's LSB (canonical von-Neumann; the Python
                        // mirror keeps the first bit of the pair too).
                        shift    <= {shift[W-2:0], first_bit};
                        bit_cnt  <= bit_cnt + 1'b1;
                        harvested_cnt <= harvested_cnt + 16'd1;
                        if (bit_cnt == W-1) begin
                            word_q  <= {shift[W-2:0], first_bit};
                            valid_q <= 1'b1;
                            bit_cnt <= {$clog2(W+1){1'b0}};
                        end
                    end
                    have_first <= 1'b0;        // either way, the pair is consumed
                end
            end
        end
    end

    assign rng_word       = word_q;
    assign rng_valid      = valid_q;
    assign bits_harvested = harvested_cnt;
    assign samples_seen   = samples_cnt;
endmodule