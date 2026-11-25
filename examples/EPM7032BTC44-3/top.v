// Example design for the fuse-map examples: an 8-bit counter with enable and asynchronous clear,
// a parity output, a comparator, and a 4-bit tri-state bus.
module top(input clk, input clrn, input en, input oe, input [3:0] k, output reg [7:0] cnt,
           output par, output eq, output [3:0] bus);
always @(posedge clk or negedge clrn)
  if (!clrn) cnt <= 8'd0; else if (en) cnt <= cnt + 8'd1;
assign par = ^cnt;
assign eq = cnt[3:0] == k;
assign bus = oe ? cnt[7:4] : 4'bz;
endmodule
