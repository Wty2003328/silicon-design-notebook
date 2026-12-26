module skid_buffer #(
    parameter int WIDTH = 8
) (
    input  logic             clk,
    input  logic             rst_n,
    // upstream (this block is the sink)
    input  logic             s_valid,
    input  logic [WIDTH-1:0] s_data,
    output logic             s_ready,
    // downstream (this block is the source)
    output logic             m_valid,
    output logic [WIDTH-1:0] m_data,
    input  logic             m_ready
);
    logic             skid_valid;             // 2nd (spill) slot occupied?
    logic [WIDTH-1:0] skid_data;
    logic             m_valid_r;              // output-register slot
    logic [WIDTH-1:0] m_data_r;

    assign s_ready = ~skid_valid;             // registered: ready iff spill empty
    assign m_valid = m_valid_r;
    assign m_data  = m_data_r;

    wire s_beat = s_valid & s_ready;          // upstream word accepted

    always_ff @(posedge clk or negedge rst_n)
        if (!rst_n) begin
            skid_valid <= 1'b0; skid_data <= '0;
            m_valid_r  <= 1'b0; m_data_r  <= '0;
        end else begin
            // output register: reload when it is empty or draining this cycle,
            // preferring the older (skid) word over the incoming word.
            if (!m_valid_r || m_ready) begin
                if (skid_valid) begin
                    m_valid_r <= 1'b1;   m_data_r <= skid_data;
                end else begin
                    m_valid_r <= s_beat; m_data_r <= s_data;
                end
            end
            // spill slot: fill it when a word arrives into a full, stalled
            // output; free it once its content moves into the output register.
            if (s_beat && m_valid_r && !m_ready && !skid_valid) begin
                skid_valid <= 1'b1; skid_data <= s_data;
            end else if (skid_valid && (!m_valid_r || m_ready)) begin
                skid_valid <= 1'b0;
            end
        end
endmodule
