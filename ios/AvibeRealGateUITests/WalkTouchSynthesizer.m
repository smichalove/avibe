#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <XCTest/XCTest.h>
#import <math.h>
#import <stdint.h>

@interface WalkXCPointerEventPath : NSObject
- (instancetype)initForTouchAtPoint:(CGPoint)point offset:(double)offset;
- (void)moveToPoint:(CGPoint)point atOffset:(double)offset;
- (void)liftUpAtOffset:(double)offset;
@end

@interface WalkXCSynthesizedEventRecord : NSObject
- (instancetype)initWithName:(NSString *)name interfaceOrientation:(UIInterfaceOrientation)orientation;
- (void)addPointerEventPath:(id)path;
- (BOOL)synthesizeWithError:(NSError **)error;
@end

@protocol WalkXCUIEventSynthesizer <NSObject>
- (void)synthesizeEvent:(id)record completion:(void (^)(BOOL result, NSError *error))completion;
@end

@interface XCUIDevice (WalkPrivateSynthesizer)
- (id<WalkXCUIEventSynthesizer>)eventSynthesizer;
@end

static int32_t WalkDispatchRecord(id record, double timeoutSec) {
    XCUIDevice *dev = [XCUIDevice sharedDevice];
    if ([dev respondsToSelector:@selector(eventSynthesizer)]) {
        id<WalkXCUIEventSynthesizer> synth = [dev eventSynthesizer];
        if (synth && [synth respondsToSelector:@selector(synthesizeEvent:completion:)]) {
            __block BOOL done = NO;
            __block BOOL ok = NO;
            [synth synthesizeEvent:record completion:^(BOOL result, NSError *error) {
                ok = result && (error == nil);
                done = YES;
            }];
            NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:timeoutSec];
            while (!done && [deadline timeIntervalSinceNow] > 0) {
                [[NSRunLoop currentRunLoop] runMode:NSDefaultRunLoopMode beforeDate:[NSDate dateWithTimeIntervalSinceNow:0.005]];
            }
            return (done && ok) ? 0 : -2;
        }
    }
    if ([record respondsToSelector:@selector(synthesizeWithError:)]) {
        NSError *err = nil;
        return [(WalkXCSynthesizedEventRecord *)record synthesizeWithError:&err] ? 0 : -3;
    }
    return -4;
}

/// Long-press at (startX, pressY) for holdBeforeMoveSec, then glide to (endX, dragY)
/// (gliding vertically in the first few steps when dragY != pressY, matching thumb-under-text drags).
int32_t WalkSynthesizeLongPressDrag(
    double startX,
    double pressY,
    double endX,
    double dragY,
    double holdBeforeMoveSec,
    double stepPt,
    double stepSec,
    double endHoldSec,
    int32_t orientationRaw
) {
    Class pathCls = NSClassFromString(@"XCPointerEventPath");
    Class recCls = NSClassFromString(@"XCSynthesizedEventRecord");
    if (!pathCls || !recCls) return -1;

    double safeStepPt = (stepPt >= 0.5 && stepPt <= 30.0) ? stepPt : 2.5;
    double safeStepSec = (stepSec >= 0.008 && stepSec <= 0.25) ? stepSec : 0.035;
    double holdSec = holdBeforeMoveSec >= 0.0 ? holdBeforeMoveSec : 0.80;

    id path = [(WalkXCPointerEventPath *)[pathCls alloc] initForTouchAtPoint:CGPointMake(startX, pressY) offset:0.0];
    double t = holdSec;
    if (t > 0.0) {
        [(WalkXCPointerEventPath *)path moveToPoint:CGPointMake(startX, pressY) atOffset:t];
    }

    double dx = endX - startX;
    double dy = dragY - pressY;
    double dist = hypot(dx, dy);
    int steps = (int)llround(dist / safeStepPt);
    if (steps < 2) steps = 2;

    int glideSteps = (fabs(dy) > 0.5 && fabs(dx) > 10.0) ? (steps < 4 ? steps : 4) : 0;
    for (int i = 1; i <= steps; i++) {
        double frac = (double)i / (double)steps;
        double x = startX + dx * frac;
        double y = (glideSteps > 0 && i <= glideSteps)
            ? (pressY + dy * ((double)i / (double)glideSteps))
            : (glideSteps > 0 ? dragY : (pressY + dy * frac));
        t += safeStepSec;
        [(WalkXCPointerEventPath *)path moveToPoint:CGPointMake(x, y) atOffset:t];
    }

    double liftOffset = t + (endHoldSec > 0.0 ? endHoldSec : safeStepSec);
    [(WalkXCPointerEventPath *)path liftUpAtOffset:liftOffset];

    UIInterfaceOrientation orientation = (UIInterfaceOrientation)(orientationRaw > 0 ? orientationRaw : UIInterfaceOrientationPortrait);
    id record = [(WalkXCSynthesizedEventRecord *)[recCls alloc] initWithName:@"walk-drag" interfaceOrientation:orientation];
    [(WalkXCSynthesizedEventRecord *)record addPointerEventPath:path];
    return WalkDispatchRecord(record, liftOffset + 20.0);
}

/// Pure hold at (x, y) for durationSec, then lift (for 10 s Press-to-Talk check).
int32_t WalkSynthesizeHold(double x, double y, double durationSec, int32_t orientationRaw) {
    Class pathCls = NSClassFromString(@"XCPointerEventPath");
    Class recCls = NSClassFromString(@"XCSynthesizedEventRecord");
    if (!pathCls || !recCls) return -1;

    id path = [(WalkXCPointerEventPath *)[pathCls alloc] initForTouchAtPoint:CGPointMake(x, y) offset:0.0];
    // Keep touch alive with tiny identical moves every 1.0 s during a long hold.
    double t = 0.0;
    while (t + 1.0 < durationSec) {
        t += 1.0;
        [(WalkXCPointerEventPath *)path moveToPoint:CGPointMake(x, y) atOffset:t];
    }
    [(WalkXCPointerEventPath *)path liftUpAtOffset:durationSec];

    UIInterfaceOrientation orientation = (UIInterfaceOrientation)(orientationRaw > 0 ? orientationRaw : UIInterfaceOrientationPortrait);
    id record = [(WalkXCSynthesizedEventRecord *)[recCls alloc] initWithName:@"walk-hold" interfaceOrientation:orientation];
    [(WalkXCSynthesizedEventRecord *)record addPointerEventPath:path];
    return WalkDispatchRecord(record, durationSec + 20.0);
}
