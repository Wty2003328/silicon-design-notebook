// Independent queue model. Only the two ports of the DUT are observed.
module scoreboard (
    input wire clk, rst_n, s_valid, m_ready,
    input wire [7:0] s_data,
    output wire ok
);
    wire s_ready, m_valid;
    wire [7:0] m_data;
    skid_buffer dut (.clk(clk), .rst_n(rst_n),
        .s_valid(s_valid), .s_ready(s_ready), .s_data(s_data),
        .m_valid(m_valid), .m_ready(m_ready), .m_data(m_data));

    reg [1:0] count;
    reg [7:0] oldest, newest;
    wire push = s_valid && s_ready;
    wire pop = m_valid && m_ready;

    always @(posedge clk) begin
        if (!rst_n) begin
            count <= 0;
            oldest <= 0;
            newest <= 0;
        end else begin
            case ({push,pop})
                2'b10: begin
                    if (count == 0) oldest <= s_data;
                    else newest <= s_data;
                    count <= count + 1'b1;
                end
                2'b01: begin
                    oldest <= newest;
                    count <= count - 1'b1;
                end
                2'b11: begin
                    // This implementation refuses input when full.
                    oldest <= s_data;
                end
                default: ;
            endcase
        end
    end
    assign ok = (count <= 2) && (s_ready == (count < 2)) &&
                (m_valid == (count != 0)) && (!m_valid || m_data == oldest);
endmodule
