# False positive jumps
four partial overlap
    bw_solid
        trace_00: C->B, B->C, C->B (should be C->B only); B->D, D->B (should be no jump)
        trace_02: B->D, D->B (should be no jump)
        trace_04: B->C, C->B (should be no jump)
    color
        trace_03: C->B, B->C (should be no jump)
eight partial overlap
    bw_solid
        trace_01: F->G, G->B, B->H (F->B, B->H )
        trace_02: C->H, H->C (should be no jump)
        trace_08: B->C, C->D are OK, the rest are spurious

what if we calculate the correlation (or similar) between a sliding window of the trace and the gt curve.
One could vary the length of the window and use threshold?
