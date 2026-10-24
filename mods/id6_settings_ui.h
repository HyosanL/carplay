/* System settings jog focus. Navigation returns IDs; rotating never clicks. */
static const int settings_jog_buttons[]={20041,20007,20008,20001,20004,20005,20080,20086,800020,800021,800022,800023};
static int id6_settings_jog(unsigned action,void *activity,int *index){
    if(!activity||!index||!find_control||!visible||!is_visible||!ui_get_rect||!ui_set_rect)return 0;
    void *frame=find_control(activity,800054);if(!frame)return 0;
    const int old_markers[]={50030,50003,50004,50001,50034};
    for(unsigned i=0;i<5;i++){void *p=find_control(activity,old_markers[i]);if(p)visible(p,0);}
    if(action==84){
        const int groups[]={94004,94005,94006,94007,94001};
        for(unsigned i=0;i<5;i++){void *p=find_control(activity,groups[i]);if(p)visible(p,0);}
        *index=0;visible(frame,0);return 1;}
    void *panel=find_control(activity,110004);
    if(!panel||!is_visible(panel))return 0;
    int count=(int)(sizeof(settings_jog_buttons)/sizeof(settings_jog_buttons[0]));
    if(*index<0||*index>=count)*index=0;
    int previous=*index;
    if(action==80)*index=0;
    else if(action==81&&*index<count-1)(*index)++;
    else if(action==82&&*index>0)(*index)--;
    if(action==80||action==81||action==82){
        int step=action==82?-1:1,chosen=-1;
        for(int i=*index;i>=0&&i<count;i+=step){
            void *candidate=find_control(activity,settings_jog_buttons[i]);
            if(candidate&&is_visible(candidate)){chosen=i;break;}}
        *index=chosen>=0?chosen:previous;
    }
    void *button=find_control(activity,settings_jog_buttons[*index]);
    if(!button||!is_visible(button)){visible(frame,0);return 1;}
    const struct id6_ui_rect *rect=ui_get_rect(button);
    if(!rect||rect->width<1||rect->width>4096||rect->height<1||rect->height>2400)return 0;
    /* Frame and button have the SAME FTU parent, so no guessed parent offset. */
    ui_place(frame,*rect);visible(frame,1);
    return action==83?settings_jog_buttons[*index]:1;
}
