// The two forms agree for all eight binary input vectors.
module expanded(input a, b, c, output y);
    assign y = (a & b) | (a & c);
endmodule

module factored(input a, b, c, output y);
    assign y = a & (b | c);
endmodule

module compare(input a, b, c, output mismatch);
    wire y0, y1;
    expanded u0 (a,b,c,y0);
    factored u1 (a,b,c,y1);
    assign mismatch = y0 ^ y1;
endmodule
