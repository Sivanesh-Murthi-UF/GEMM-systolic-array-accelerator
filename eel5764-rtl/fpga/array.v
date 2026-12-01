// Physical P x P array, with run-time cropped active dimensions h,w.
module eel_array #(parameter P=4,DW=32,AW=32)(
 input wire clk,reset,clear,en,
 input wire [8:0] h,w,
 input wire [P*DW-1:0] left,top,
 output wire [P*P*AW-1:0] result,
 output wire overflow);
 wire [DW-1:0] ar[0:P*P-1],br[0:P*P-1];
 wire [P*P-1:0] ov;
 genvar i,j;
 generate for(i=0;i<P;i=i+1)begin:rows
  for(j=0;j<P;j=j+1)begin:cols
   wire [DW-1:0] ai,bi;
   if(j==0)assign ai=left[i*DW+:DW];else assign ai=ar[i*P+j-1];
   if(i==0)assign bi=top[j*DW+:DW];else assign bi=br[(i-1)*P+j];
   eel_pe #(.DW(DW),.AW(AW)) pe(clk,reset,clear,en && i<h && j<w,
    ai,bi,ar[i*P+j],br[i*P+j],result[(i*P+j)*AW+:AW],ov[i*P+j]);
  end
 end endgenerate
 assign overflow=|ov;
endmodule
