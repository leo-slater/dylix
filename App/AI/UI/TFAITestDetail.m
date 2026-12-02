#import "../../DXLocalization.h"
#import "TFAITestDetail.h"
#import "TFAIUIHelpers.h"
#import "../Providers/TFAIProtocol.h"
#import "../Providers/TFAIRegistry.h"
static NSString *TFProbeTitle(NSString *key){return @{@"text":DXText(@"文本响应"),@"stream":DXText(@"流式响应"),@"image":DXText(@"图片理解"),@"tools":DXText(@"工具调用"),@"thinking":DXText(@"深度思考")}[key]?:DXText(@"能力测试");}
static NSString *TFProbeState(NSString *state){return @{@"pass":DXText(@"✅ 本次验证通过"),@"fail":DXText(@"❌ 本次请求失败"),@"unknown":DXText(@"⚠️ 本次未证实"),@"running":DXText(@"正在测试"),@"pending":DXText(@"尚未测试")}[state]?:DXText(@"尚未测试");}
NSDictionary *TFAIRecordProbeResult(NSMutableDictionary *connection,NSString *capability,NSDictionary *result,NSError *error){
 BOOL pass=!error&&[result[@"status"] isEqual:@"supported"];NSString *detail=error.localizedDescription?:result[@"detail"]?:DXText(@"服务已响应，但本次回答未提供足够的能力证据。");
 NSDictionary *diagnostics=[result[@"diagnostics"] isKindOfClass:NSDictionary.class]?result[@"diagnostics"]:[error.userInfo[@"diagnostics"] isKindOfClass:NSDictionary.class]?error.userInfo[@"diagnostics"]:@{};
 NSString *secret=[TFAIConnections secret:connection[@"id"]?:@""];diagnostics=TFAISanitizeProbeDiagnostics(diagnostics,secret);detail=TFAISanitizeProbeDiagnostics(@{@"reason":detail},secret)[@"reason"]?:DXText(@"测试已完成");
 NSMutableDictionary *record=[@{@"state":pass?@"pass":error?@"fail":@"unknown",@"detail":detail,@"diagnostics":diagnostics} mutableCopy];
 BOOL sameScope=!connection[@"capabilitiesScope"]||[connection[@"capabilitiesScope"] isEqual:TFAICapabilityScope(connection)];
 NSMutableDictionary *caps=sameScope?[connection[@"capabilities"] mutableCopy]:nil;caps=caps?:[NSMutableDictionary new];if(pass||![caps[capability] isEqual:@"supported"])caps[capability]=pass?@"supported":@"unknown";connection[@"capabilities"]=caps;connection[@"capabilitiesScope"]=TFAICapabilityScope(connection);
 NSMutableDictionary *results=sameScope?[connection[@"testResults"] mutableCopy]:nil;results=results?:[NSMutableDictionary new];results[capability]=record;connection[@"testResults"]=results;connection[@"testedAt"]=@(NSDate.date.timeIntervalSince1970);
 NSError *saveError=nil;if(![TFAIConnections save:connection secret:nil error:&saveError])record[@"saveWarning"]=saveError.localizedDescription?:DXText(@"测试记录保存失败");
 [NSNotificationCenter.defaultCenter postNotificationName:@"TFAIProbeResultChanged" object:connection[@"id"] userInfo:@{@"capability":capability,@"record":record}];
 return record;
}
static NSString *TFValue(id obj){if([obj isKindOfClass:NSString.class])return obj;if([NSJSONSerialization isValidJSONObject:obj])return [[NSString alloc]initWithData:[NSJSONSerialization dataWithJSONObject:obj options:NSJSONWritingPrettyPrinted error:nil] encoding:NSUTF8StringEncoding];return obj?[obj description]:DXText(@"未记录");}
NSString *TFAIProbeReport(NSDictionary *record,NSString *capability){
 NSDictionary *d=[record[@"diagnostics"] isKindOfClass:NSDictionary.class]?record[@"diagnostics"]:@{};NSMutableString *report=[NSMutableString stringWithFormat:@"Dylix · %@\n%@\n%@\n",TFProbeTitle(capability),TFProbeState(record[@"state"]),record[@"detail"]?:DXText(@"尚无测试记录")];
 NSArray *fields=@[@[@"timestamp",DXText(@"测试时间")],@[@"duration",DXText(@"耗时（秒）")],@[@"protocol",DXText(@"协议")],@[@"model",DXText(@"模型")],@[@"endpoint",DXText(@"请求地址")],@[@"httpStatus",DXText(@"HTTP状态")],@[@"requestSummary",DXText(@"测试内容")],@[@"expected",DXText(@"预期结果")],@[@"reason",DXText(@"判定原因")],@[@"responseText",DXText(@"模型实际回答")],@[@"responseBody",DXText(@"服务原始响应（截断并脱敏）")],@[@"reasoningSummary",DXText(@"实际发送的思考参数")]];
 for(NSArray *f in fields)if(d[f[0]])[report appendFormat:@"\n%@\n%@\n",f[1],TFValue(d[f[0]])];
 if(record[@"saveWarning"])[report appendFormat:DXText(@"\n保存提示：%@\n"),record[@"saveWarning"]];
 [report appendString:DXText(@"\n测试仅使用内置样例；未发送项目、会话或用户附件。测试是可选诊断，不是启用条件；测试失败不会禁用功能。\n")];
 return report;
}
@interface TFAITestDetail : UITableViewController
@property NSMutableDictionary *connection;
@property NSString *capability;
@property NSDictionary *record;
@property NSArray<NSArray<NSDictionary *> *> *sections;
@property TFAITransport *transport;
@property BOOL busy,allowRetest;
@end
@implementation TFAITestDetail
- (void)viewDidLoad{[super viewDidLoad];self.title=TFProbeTitle(self.capability);self.tableView.rowHeight=UITableViewAutomaticDimension;self.tableView.estimatedRowHeight=90;self.navigationItem.rightBarButtonItems=@[AIBar(@"doc.on.doc",DXText(@"复制完整测试结果"),self,@selector(copyReport)),AIBar(@"arrow.clockwise",DXText(@"重新测试此项"),self,@selector(retest))];self.navigationItem.rightBarButtonItems.lastObject.enabled=self.allowRetest;[NSNotificationCenter.defaultCenter addObserver:self selector:@selector(probeChanged:) name:@"TFAIProbeResultChanged" object:nil];[self rebuild];}
- (void)dealloc{[NSNotificationCenter.defaultCenter removeObserver:self];}
- (void)probeChanged:(NSNotification *)note{if([note.object isEqual:self.connection[@"id"]]&&[note.userInfo[@"capability"] isEqual:self.capability]){self.record=note.userInfo[@"record"];[self rebuild];}}
- (void)rebuild{
 NSDictionary *d=[self.record[@"diagnostics"] isKindOfClass:NSDictionary.class]?self.record[@"diagnostics"]:@{};
 NSMutableArray *summary=[NSMutableArray arrayWithObject:@{@"title":TFProbeState(self.record[@"state"]),@"text":self.record[@"detail"]?:DXText(@"尚未测试。点击右上角重试图标测试此项。")}];
 for(NSArray *f in @[@[@"protocol",DXText(@"协议")],@[@"model",DXText(@"模型")],@[@"endpoint",DXText(@"实际请求地址")],@[@"httpStatus",DXText(@"HTTP 状态")],@[@"timestamp",DXText(@"测试时间")],@[@"duration",DXText(@"耗时")]])if(d[f[0]]){NSString *value=TFValue(d[f[0]]);if([f[0] isEqual:@"timestamp"]&&[d[f[0]] isKindOfClass:NSNumber.class]){NSDateFormatter *format=[NSDateFormatter new];format.dateFormat=@"yyyy/MM/dd HH:mm:ss";value=[format stringFromDate:[NSDate dateWithTimeIntervalSince1970:[d[f[0]] doubleValue]]];}if([f[0] isEqual:@"duration"])value=[NSString stringWithFormat:DXText(@"%.2f 秒"),[d[f[0]] doubleValue]];[summary addObject:@{@"title":f[1],@"text":value}];}
 NSMutableArray *request=[NSMutableArray new];if(d[@"testImage"])[request addObject:@{@"title":DXText(@"本次测试图片"),@"image":d[@"testImage"]}];[request addObject:@{@"title":DXText(@"测试提示词与发送内容"),@"text":TFValue(d[@"requestSummary"]?:DXText(@"历史版本未记录测试内容，请重新测试此项。")),@"mono":@YES}];if(d[@"reasoningSummary"])[request addObject:@{@"title":DXText(@"实际发送的思考参数"),@"text":TFValue(d[@"reasoningSummary"]),@"mono":@YES}];if(d[@"expected"])[request addObject:@{@"title":DXText(@"预期结果"),@"text":TFValue(d[@"expected"])}];
 NSMutableArray *response=[NSMutableArray new];for(NSArray *f in @[@[@"reason",DXText(@"判定原因")],@[@"responseText",DXText(@"模型实际回答")],@[@"responseBody",DXText(@"服务原始响应 · 已截断并脱敏")]])if(d[f[0]])[response addObject:@{@"title":f[1],@"text":TFValue(d[f[0]]),@"mono":@(![f[0] isEqual:@"reason"])}];if(!response.count)[response addObject:@{@"title":DXText(@"暂无详细响应"),@"text":DXText(@"历史版本只保存了结论。重新测试后可查看请求内容、HTTP 状态和模型实际回答。")}];
 self.sections=@[summary,request,response];[self.tableView reloadData];
}
- (NSInteger)numberOfSectionsInTableView:(UITableView *)t{return self.sections.count;}
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s{return self.sections[s].count;}
- (NSString *)tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s{return @[DXText(@"测试结果"),DXText(@"内置测试样例"),DXText(@"响应与判定")][s];}
- (NSString *)tableView:(UITableView *)t titleForFooterInSection:(NSInteger)s{return s==2?DXText(@"结果只反映本次请求。服务路由、图片格式、提示词和模型实际输出均会影响结论。长按文字可选中复制，也可用右上角复制完整结果。"):nil;}
- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)i{
 NSDictionary *row=self.sections[i.section][i.row];UITableViewCell *c=[[UITableViewCell alloc]initWithStyle:UITableViewCellStyleDefault reuseIdentifier:nil];c.selectionStyle=UITableViewCellSelectionStyleNone;
 UIStackView *stack=[UIStackView new];stack.axis=UILayoutConstraintAxisVertical;stack.spacing=8;stack.translatesAutoresizingMaskIntoConstraints=NO;[c.contentView addSubview:stack];UILabel *title=[UILabel new];title.text=row[@"title"];title.font=[UIFont preferredFontForTextStyle:UIFontTextStyleCaption1];title.textColor=UIColor.secondaryLabelColor;title.numberOfLines=0;[stack addArrangedSubview:title];
 if(row[@"image"]){NSString *encoded=[row[@"image"] isKindOfClass:NSString.class]?row[@"image"]:nil;if([encoded hasPrefix:@"data:"])encoded=[encoded componentsSeparatedByString:@","].lastObject;NSData *data=[[NSData alloc]initWithBase64EncodedString:encoded?:@"" options:0];UIImageView *image=[[UIImageView alloc]initWithImage:[UIImage imageWithData:data]];image.contentMode=UIViewContentModeScaleAspectFit;[image.heightAnchor constraintEqualToConstant:170].active=YES;image.accessibilityLabel=DXText(@"发送给模型的内置测试图片");[stack addArrangedSubview:image];}
 else {UITextView *text=[UITextView new];text.editable=NO;text.scrollEnabled=NO;text.backgroundColor=UIColor.clearColor;text.textContainerInset=UIEdgeInsetsZero;text.textContainer.lineFragmentPadding=0;text.text=row[@"text"];text.font=[row[@"mono"] boolValue]?[UIFont monospacedSystemFontOfSize:12 weight:UIFontWeightRegular]:[UIFont preferredFontForTextStyle:UIFontTextStyleSubheadline];text.textColor=UIColor.labelColor;[stack addArrangedSubview:text];}
 [NSLayoutConstraint activateConstraints:@[[stack.topAnchor constraintEqualToAnchor:c.contentView.topAnchor constant:12],[stack.bottomAnchor constraintEqualToAnchor:c.contentView.bottomAnchor constant:-12],[stack.leadingAnchor constraintEqualToAnchor:c.contentView.leadingAnchor constant:16],[stack.trailingAnchor constraintEqualToAnchor:c.contentView.trailingAnchor constant:-16]]];return c;
}
- (void)copyReport{UIPasteboard.generalPasteboard.string=TFAIProbeReport(self.record,self.capability);UIBarButtonItem *copy=self.navigationItem.rightBarButtonItems.firstObject;copy.image=[UIImage systemImageNamed:@"checkmark"];dispatch_after(dispatch_time(DISPATCH_TIME_NOW,1.5*NSEC_PER_SEC),dispatch_get_main_queue(),^{copy.image=[UIImage systemImageNamed:@"doc.on.doc"];});}
- (void)retest{if(self.busy||!self.allowRetest)return;if(![self.connection[@"model"] length]){AIAlert(self,DXText(@"请选择模型"),DXText(@"选择模型后再测试此项。"));return;}self.busy=YES;self.navigationItem.rightBarButtonItems.lastObject.enabled=NO;self.record=@{@"state":@"running",@"detail":DXText(@"正在发送内置测试样例…")};[self rebuild];self.transport=[TFAITransport new];__weak typeof(self) weak=self;[self.transport probe:[self.connection copy] capability:self.capability completion:^(NSDictionary *result,NSError *error){TFAITestDetail *s=weak;if(!s)return;s.busy=NO;s.navigationItem.rightBarButtonItems.lastObject.enabled=YES;s.record=TFAIRecordProbeResult(s.connection,s.capability,result,error);[s rebuild];}];}
- (void)viewDidDisappear:(BOOL)animated{[super viewDidDisappear:animated];if(self.isMovingFromParentViewController){[self.transport cancel];}}
@end
UIViewController *TFAITestDetailController(NSMutableDictionary *connection,NSString *capability,NSDictionary *record,BOOL allowRetest){TFAITestDetail *v=[[TFAITestDetail alloc]initWithStyle:UITableViewStyleInsetGrouped];v.connection=connection;v.capability=capability;v.record=record?:@{};v.allowRetest=allowRetest;return v;}
